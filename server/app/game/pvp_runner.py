from __future__ import annotations
import asyncio
import logging
import time
from inspect import isawaitable
from dataclasses import dataclass
from typing import Awaitable, Callable
from .ai import queue_ai_turn
from .engine import TICK_MS, CommandRejected
from .models import BattleStatus
from .pvp_session import PvPSessionService
from .pvp_websocket import PvPWebSocketAdapter

SleepFunc = Callable[[float], Awaitable[None]]

@dataclass(slots=True)
class RunnerStats:
    # Broadcast counters count accepted delivery requests (queued in the
    # application). PvPConnection.messages_sent counts successful socket sends.
    ticks_executed: int = 0
    live_event_broadcasts: int = 0
    snapshot_broadcasts: int = 0
    match_finished_broadcasts: int = 0
    closed_connections: int = 0
    ai_decisions: int = 0
    match_finished_callback_failures: int = 0

class PvPTickRunner:
    def __init__(
        self,
        service: PvPSessionService,
        websocket_adapter: PvPWebSocketAdapter,
        *,
        sleep_func: SleepFunc = asyncio.sleep,
        clock_func: Callable[[], float] = time.monotonic,
        snapshot_every_ticks: int = 10,
        ai_decision_interval_ms: int = 5_000,
        ai_turn=queue_ai_turn,
        match_finished_callback=None,
        completion_timeout_seconds: float = 5.0,
    ):
        self.service=service
        self.websocket_adapter=websocket_adapter
        self.sleep_func=sleep_func
        self.clock_func=clock_func
        self.snapshot_every_ticks=snapshot_every_ticks
        self.ai_decision_interval_ms=max(1_000,int(ai_decision_interval_ms))
        self.ai_turn = ai_turn
        self.match_finished_callback=match_finished_callback
        self.completion_timeout_seconds = max(.01, float(completion_timeout_seconds))
        self.tick_interval_seconds=TICK_MS/1000.0
        self._tasks={}
        self._stats={}

    def is_running(self,session_id: str) -> bool:
        task=self._tasks.get(session_id)
        return task is not None and not task.done()

    def stats_for(self,session_id: str) -> RunnerStats:
        return self._stats.setdefault(session_id,RunnerStats())

    async def ensure_started(self,session_id: str) -> None:
        session=self.service.get_session(session_id)
        if session.engine.state.status != BattleStatus.RUNNING:
            return
        if self.is_running(session_id):
            return
        self._stats.setdefault(session_id,RunnerStats())
        self._tasks[session_id]=asyncio.create_task(
            self._run_loop(session_id)
        )

    async def stop_session(self,session_id: str) -> None:
        task=self._tasks.pop(session_id,None)
        if task is None:
            return
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    async def stop_all(self) -> None:
        for session_id in tuple(self._tasks):
            await self.stop_session(session_id)

    async def discard_session(self, session_id: str) -> None:
        """Release an abandoned local session without recording a match result."""
        try:
            await self.stop_session(session_id)
        finally:
            self._stats.pop(session_id, None)
            self.service.delete_session(session_id)

    async def run_single_tick(self,session_id: str) -> bool:
        session=self.service.get_session(session_id)
        if session.engine.state.status != BattleStatus.RUNNING:
            return False
        if session.idle_pause_seconds is not None:
            idle = self.service.now_func() - session.last_activity_at
            if idle >= (session.disconnected_ttl_seconds or self.service.disconnected_ttl_seconds):
                await self._abandon_session(session_id)
                return False
            if idle >= session.idle_pause_seconds:
                return True
        stats=self.stats_for(session_id)
        if self.service.countdown_remaining_ms(session_id):
            # Both boards show the same server-owned start gate. Neither AI,
            # energy regeneration nor combat advances behind the overlay.
            stats.snapshot_broadcasts += await self.websocket_adapter.broadcast_snapshot(session_id)
            return True
        # Kısa ilk-savaş ipuçlarında motor çalışır; yalnız rakibin ilk hamlesini
        # betik belirler. GEÇ anında normal AI kararlarına dönülür.
        director=session.tutorial
        if director is not None:
            running=director.before_tick(self.service.now_func())
            if director.abandoned:
                await self._abandon_session(session_id)
                return False
            if not running:
                if director.consume_dirty():
                    stats.live_event_broadcasts += await self.websocket_adapter.broadcast_live_events(session_id)
                    stats.snapshot_broadcasts += await self.websocket_adapter.broadcast_snapshot(session_id)
                return True
        for ai_player_id in (() if director is not None else sorted(session.ai_player_ids)):
            next_decision_at=session.ai_next_decision_at_ms.get(
                ai_player_id,
                0,
            )
            if session.engine.state.elapsed_ms < next_decision_at:
                continue
            opponent_player_id=next(
                (
                    player_id
                    for player_id in sorted(session.engine.state.players)
                    if player_id != ai_player_id
                ),
                None,
            )
            options = session.ai_profile_options.get(ai_player_id, {})
            if opponent_player_id is not None:
                try:
                    mistake_rate = options.get("mistake_rate", 0)
                    if next_decision_at == 0:
                        mistake_rate = options.get("opening_mistake_rate", mistake_rate)
                    plan = self.ai_turn(
                        session.engine,
                        ai_player_id,
                        opponent_player_id,
                        session.ai_archetypes.get(ai_player_id, "balanced"),
                        float(mistake_rate),
                    )
                except CommandRejected:
                    # The engine drains the queue below; try the AI again on the next tick.
                    continue
                if plan is not None:
                    stats.ai_decisions+=1
            session.ai_next_decision_at_ms[ai_player_id]=(
                session.engine.state.elapsed_ms
                + int(options.get("decision_delay_ms", self.ai_decision_interval_ms))
            )
        self.service.step(session_id)
        session.result_delivery_pending = session.engine.state.status == BattleStatus.FINISHED
        stats.ticks_executed+=1
        if director is not None:
            director.after_tick()
        stats.live_event_broadcasts += await self.websocket_adapter.broadcast_live_events(session_id)
        snapshot_sent = stats.ticks_executed % self.snapshot_every_ticks == 0
        # Sahne değişti: istemci yeni sahneyi bir sonraki dönemi beklemeden görsün.
        if director is not None and director.consume_dirty():
            snapshot_sent = True
        if snapshot_sent:
            stats.snapshot_broadcasts += await self.websocket_adapter.broadcast_snapshot(session_id)

        if session.engine.state.status == BattleStatus.FINISHED:
            # Match projections must be durable before the terminal envelope is
            # visible.  Otherwise the client can ask for /post-match in the
            # small window between the result broadcast and persistence and
            # remain on a pending reward state.
            if self.match_finished_callback is not None:
                try:
                    completion = self.match_finished_callback(
                        session.engine.state
                    )
                    if isawaitable(completion):
                        await asyncio.wait_for(completion, timeout=self.completion_timeout_seconds)
                except Exception as exc:
                    # Projection failure is recorded, but the terminal result
                    # is still delivered so the battle itself never hangs.
                    stats.match_finished_callback_failures += 1
                    logging.getLogger(__name__).warning("Battle projection requires recovery (%s)", type(exc).__name__)

            # A final board can be shown during persistence, but it must not
            # authorize progression sync yet (including a concurrent reconnect).
            session.result_delivery_pending = False

            # Anlık görüntü her karede gitmez. Savaş arada bir karede bittiyse
            # (ör. modül ve çekirdek aynı saniyede öldü) son tahta da gönderilir;
            # yoksa istemcide ölü modül eski görüntüyle kalır.
            if not snapshot_sent:
                stats.snapshot_broadcasts += await self.websocket_adapter.broadcast_snapshot(session_id)

            stats.match_finished_broadcasts += (
                await self.websocket_adapter.broadcast_match_finished(
                    session_id
                )
            )
            stats.closed_connections += (
                await self.websocket_adapter.close_finished_session_connections(
                    session_id
                )
            )

        return True

    async def _abandon_session(self,session_id: str) -> None:
        """Yarım bırakılan eğitim savaşını sonuç yazmadan kapatır."""
        try:
            await self.websocket_adapter.close_finished_session_connections(session_id)
        except Exception:
            pass  # Oturum zaten temizlenmiş olabilir.
        self.service.delete_session(session_id)
        self._stats.pop(session_id, None)

    async def run_ticks(self,session_id: str,count: int) -> int:
        executed=0
        for _ in range(count):
            if not await self.run_single_tick(session_id):
                break
            executed+=1
        return executed

    async def _run_loop(self,session_id: str) -> None:
        next_tick_at = self.clock_func()
        try:
            while True:
                session=self.service.get_session(session_id)
                if session.engine.state.status != BattleStatus.RUNNING:
                    break
                if not await self.run_single_tick(session_id):
                    break
                if session.engine.state.status != BattleStatus.RUNNING:
                    break
                next_tick_at += self.tick_interval_seconds
                now = self.clock_func()
                if next_tick_at < now:
                    # Do not replay missed ticks in a catch-up burst after an
                    # event-loop stall. Resume a regular cadence instead.
                    next_tick_at = now + self.tick_interval_seconds
                await self.sleep_func(max(0.0, next_tick_at - now))
        except Exception as exc:
            logging.getLogger(__name__).error("Battle runner stopped unexpectedly (%s)", type(exc).__name__)
        finally:
            self._tasks.pop(session_id,None)

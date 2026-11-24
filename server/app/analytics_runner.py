"""Observe a genuine first engine tick without changing engine/balance bytes."""
import logging
from inspect import isawaitable
from .game.models import BattleStatus
from .game.pvp_runner import PvPTickRunner

class ObservedPvPTickRunner(PvPTickRunner):
    def __init__(self,*args,match_started_callback=None,**kwargs):
        self.match_started_callback=match_started_callback
        self._first_ticks=set()
        finish=kwargs.pop('match_finished_callback',None)
        self._observed_finish=finish is not None
        async def finished(state):
            if state.battle_id in self._first_ticks and state.tick>0:
                self._observe(self.service.get_session(state.battle_id))
            result=finish(state)
            if isawaitable(result):return await result
            return result
        super().__init__(*args,match_finished_callback=finished if finish else None,**kwargs)

    def _observe(self,session):
        if self.match_started_callback:
            try:self.match_started_callback(session)
            except Exception:logging.getLogger(__name__).warning('Optional battle-start measurement unavailable')

    async def run_single_tick(self,session_id):
        session=self.service.get_session(session_id)
        before=session.engine.state.tick
        if before==0:self._first_ticks.add(session_id)
        try:
            result=await super().run_single_tick(session_id)
            if before==0 and session.engine.state.tick>0 and (session.engine.state.status!=BattleStatus.FINISHED or not self._observed_finish):
                self._observe(session)
            return result
        finally:self._first_ticks.discard(session_id)

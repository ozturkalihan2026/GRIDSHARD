from .core_balance import core_power_threshold
from .operations import module_is_operational
from copy import deepcopy
from dataclasses import dataclass, field
import time
from math import ceil
from typing import Callable

from .engine import INACTIVITY_FORFEIT_MS, TICK_MS, BattleEngine
from . import countershot_cannon, current_storm, impact_brace
from .lock_cannon import aim_view, is_aiming
from .ai_archetypes import normalize_ai_archetype_id
from .models import BattleCommand, BattleState, BattleStatus, ModuleStatus
from .pvp_setup import (
    PvPSetupPayload,
    PvPSetupValidationError,
    validate_setup_payload,
)
from .talents import default_ai_talents
from ..arena_canon import MODULES
from .tutorial import ACK_COMMAND as TUTORIAL_ACK_COMMAND, deck_supports_tutorial


MAX_PVP_PLAYERS = 2
RECENT_LOCAL_COMMAND_LIMIT = 256
_IMMUTABLE_EVENT_VALUE_TYPES = frozenset({str, int, float, bool, type(None)})

OWNER_ONLY_EVENT_TYPES = frozenset({
    "battle_pool_set",
    "circuit_credits_awarded",
    "circuit_credits_spent",
    "command_received",
    "command_rejected",
    "core_power_ready",
    "core_power_replayed",
    "inactivity_warning",
})

PRIVATE_RESULT_FIELDS = frozenset({
    "current_from_damage",
    "circuit_credits",
})


class PvPSessionError(ValueError):
    pass


def module_signature_badges(player,module,elapsed_ms):
    if module.status!=ModuleStatus.ACTIVE:return []
    state=module.mechanic_state;badges=[]
    from . import impact_guard
    if module.definition.id == impact_guard.IDENTITY:
        badges.append({'kind': 'impact_guard', 'value': impact_guard.charge(module), 'max': impact_guard.HITS_TO_CHARGE})
    mark=module.debuffs.get('core_execution')
    if mark:badges.append({'kind':'execution','value':max(0,ceil((mark.data['execute_at_ms']-elapsed_ms)/1000))})
    for key,kind in (('plasma_dot','plasma_dot'),('ember_burn','ember_burn'),('missile_followup','fuse')):
        effect=module.debuffs.get(key)
        if effect and not effect.is_expired(elapsed_ms):badges.append({'kind':kind,'value':effect.data.get('ticks',1),'remaining_ms':max(0,effect.expires_at_ms-elapsed_ms)})
    ward=module.persistent_effects.get('v7_cleanse_guard')
    if ward and not ward.is_expired(elapsed_ms):badges.append({'kind':'control_guard'})
    mode=player.core_signature_state.get('v5_mode') if module.definition.id=='core' else None
    if mode and mode['ends_at_ms']>elapsed_ms:badges.append({'kind':'core_firing','value':ceil((mode['ends_at_ms']-elapsed_ms)/1000)})
    if module.definition.id=='quantum_repeater':
        count=int(state.get('v2_same_hits',0))%4
        if count:badges.append({'kind':'repeat','value':count,'max':4})
    from .battle_actions_v2 import params
    from .operations import module_is_operational
    if module.definition.id=='phase_armor' and module_is_operational(module) and elapsed_ms%max(TICK_MS,module.definition.cooldown_ms)<params(module)['phase_ms']:
        badges.append({'kind':'phase'})
    if state.get('v2_windup'):badges.append({'kind':'lock'})
    if state.get('v2_damage_charge'):badges.append({'kind':'boost','value':round(state['v2_damage_charge']['value']*100)})
    if state.get('v2_speed_charge'):badges.append({'kind':'speed'})
    if 'v4_repair' in module.persistent_effects:badges.append({'kind':'regeneration'})
    quantum=module.persistent_effects.get('v4_quantum_guard')
    if quantum and quantum.data['hits']>0:badges.append({'kind':'quantum_guard','value':quantum.data['hits']})
    shields=sum(int(v.data.get('shield_hp',0)) for k,v in module.persistent_effects.items() if k.startswith('v2_shield_') and not v.is_expired(elapsed_ms))
    if shields:badges.append({'kind':'shield','value':shields})
    for key in ('emp_disabled','virus'):
        effect=module.debuffs.get(key)
        if effect and effect.expires_at_ms>elapsed_ms:
            badges.append({'kind':'paused' if key=='emp_disabled' else 'slowed','value':ceil((effect.expires_at_ms-elapsed_ms)/1000)})
    return badges[:3]


def core_signature_badges(player,core,elapsed_ms):
    return module_signature_badges(player,core,elapsed_ms)


@dataclass(slots=True)
class PvPPlayerSlot:
    player_id: str
    slot_index: int
    display_name: str = ""
    connected: bool = True
    last_command_sequence: int = 0
    acknowledged_event_cursor: int = 0
    setup_submitted: bool = False
    ready: bool = False
    recent_local_command_ids: dict[str, None] = field(default_factory=dict)


@dataclass(slots=True)
class PvPSession:
    session_id: str
    engine: BattleEngine
    slots: dict[str, PvPPlayerSlot] = field(default_factory=dict)
    setup_required: bool = False
    auto_start_when_ready: bool = False
    created_at: float = 0.0
    last_activity_at: float = 0.0
    finished_at: float | None = None
    combat_starts_at: float = 0.0
    result_delivery_pending: bool = False
    polling_only: bool = False
    idle_pause_seconds: float | None = None
    disconnected_ttl_seconds: float | None = None
    ai_player_ids: set[str] = field(default_factory=set)
    ai_next_decision_at_ms: dict[str, int] = field(default_factory=dict)
    ai_archetypes: dict[str, str] = field(default_factory=dict)
    ai_profile_options: dict[str, dict] = field(default_factory=dict)
    ai_level_reference_player_ids: dict[str, str] = field(default_factory=dict)
    # İlk oyun deneyimi: yönetmenli ilk savaş (bkz. tutorial.TutorialDirector).
    tutorial: object | None = None

    @property
    def is_full(self) -> bool:
        return len(self.slots) == MAX_PVP_PLAYERS

    @property
    def snapshot_revision(self) -> int:
        return self.engine.state.tick

    def slot_for(self, player_id: str) -> PvPPlayerSlot:
        try:
            return self.slots[player_id]
        except KeyError as exc:
            raise PvPSessionError(
                "Oyuncu bu PvP oturumuna kayıtlı değil."
            ) from exc


class PvPSessionService:
    def __init__(
        self,
        *,
        now_func: Callable[[], float] = time.monotonic,
        waiting_ttl_seconds: float = 180.0,
        disconnected_ttl_seconds: float = 90.0,
        finished_ttl_seconds: float = 300.0,
        inactivity_forfeit_ms: int | None = INACTIVITY_FORFEIT_MS,
        countdown_seconds: float = 0.0,
    ):
        self._sessions: dict[str, PvPSession] = {}
        self.inactivity_forfeit_ms = inactivity_forfeit_ms
        self.now_func = now_func
        self.countdown_seconds = min(3.0, max(0.0, float(countdown_seconds)))
        self.waiting_ttl_seconds = waiting_ttl_seconds
        self.disconnected_ttl_seconds = disconnected_ttl_seconds
        self.finished_ttl_seconds = finished_ttl_seconds

    def create_session(
        self,
        session_id: str,
        *,
        setup_required: bool = False,
        auto_start_when_ready: bool = False,
        match_type: str = "ranked_pvp",
        season_id: str = "core_awakening_s0",
        ranked_eligible: bool = True,
        normalized: bool = True,
    ) -> PvPSession:
        if session_id in self._sessions:
            raise PvPSessionError(
                "Aynı kimlikte PvP oturumu zaten mevcut."
            )

        normalized = bool(normalized)
        engine = BattleEngine(
            BattleState(
                battle_id=session_id,
                match_type=match_type,
                season_id=season_id,
                ranked_eligible=ranked_eligible,
                normalized=normalized,
            ),
            inactivity_forfeit_ms=self.inactivity_forfeit_ms,
        )
        now = self.now_func()
        session = PvPSession(
            session_id=session_id,
            engine=engine,
            setup_required=setup_required,
            auto_start_when_ready=auto_start_when_ready,
            created_at=now,
            last_activity_at=now,
        )
        self._sessions[session_id] = session
        return session

    def get_session(self, session_id: str) -> PvPSession:
        try:
            return self._sessions[session_id]
        except KeyError as exc:
            raise PvPSessionError(
                "PvP oturumu bulunamadı."
            ) from exc

    def join(
        self,
        session_id: str,
        player_id: str,
        *,
        display_name: str | None = None,
    ) -> PvPPlayerSlot:
        session = self.get_session(session_id)

        if player_id in session.slots:
            slot = session.slots[player_id]
            slot.connected = True
            if display_name:
                slot.display_name = str(display_name).strip()[:24]
            self._touch(session)
            return slot

        if session.is_full:
            raise PvPSessionError(
                "PvP oturumu iki oyuncu ile dolu."
            )

        slot = PvPPlayerSlot(
            player_id=player_id,
            slot_index=len(session.slots),
            display_name=(str(display_name).strip()[:24] if display_name else player_id),
            connected=True,
        )
        session.slots[player_id] = slot
        session.engine.add_player(player_id)
        session.engine.state.account_player_ids = tuple(sorted(session.slots))
        self._touch(session)
        return slot

    def disconnect(
        self,
        session_id: str,
        player_id: str,
    ) -> None:
        slot = self.get_session(session_id).slot_for(
            player_id
        )
        slot.connected = False
        self._touch(self.get_session(session_id))

    def mark_ai_player(
        self,
        session_id: str,
        player_id: str,
        *,
        first_decision_at_ms: int = 0,
        archetype_id: str = "balanced",
    ) -> None:
        session = self.get_session(session_id)
        session.slot_for(player_id)
        session.ai_player_ids.add(player_id)
        session.engine.state.account_player_ids = tuple(
            sorted(set(session.slots) - session.ai_player_ids)
        )
        session.ai_next_decision_at_ms[player_id] = max(
            0,
            int(first_decision_at_ms),
        )
        session.ai_archetypes[player_id] = normalize_ai_archetype_id(
            archetype_id
        )
        self._touch(session)

    def submit_setup(
        self,
        session_id: str,
        player_id: str,
        payload: PvPSetupPayload,
    ) -> None:
        session = self.get_session(session_id)
        slot = session.slot_for(player_id)

        if session.engine.state.status != BattleStatus.WAITING:
            raise PvPSessionError(
                "PvP kurulumu yalnızca maç başlamadan gönderilebilir."
            )

        try:
            validate_setup_payload(payload)
        except PvPSetupValidationError as exc:
            raise PvPSessionError(str(exc)) from exc

        player = session.engine.state.players[player_id]
        unlocked = session.engine.state.player_unlocked_modules.get(player_id)
        if unlocked is not None and any(module_id not in unlocked for module_id in payload.battle_pool_ids):
            raise PvPSessionError("Destede henüz açılmamış kart var. Modüller ekranından açık kartları seçin.")
        director = session.tutorial
        if (
            director is not None
            and player_id == director.player_id
            and not deck_supports_tutorial(payload.battle_pool_ids)
        ):
            # Eğitim kartları destede yok: savaş yönetilmez, AI normal oynar.
            director.release()
            session.tutorial = None
        player.modules.clear()
        player.battle_pool = None
        slot.ready = False

        session.engine.set_battle_pool(
            player_id,
            payload.battle_pool_ids,
        )

        for placement in payload.initial_modules:
            session.engine.grant_module(
                player_id,
                placement.instance_id,
                placement.definition_id,
            )
            session.engine.set_initial_active_module(
                player_id,
                placement.instance_id,
                placement.x,
                placement.y,
            )

        slot.setup_submitted = True
        self._touch(session)

    def set_ready(
        self,
        session_id: str,
        player_id: str,
        ready: bool,
    ) -> None:
        session = self.get_session(session_id)
        slot = session.slot_for(player_id)

        if session.engine.state.status != BattleStatus.WAITING:
            raise PvPSessionError(
                "Hazır durumu yalnızca maç başlamadan değiştirilebilir."
            )
        if ready and not slot.setup_submitted:
            raise PvPSessionError(
                "Oyuncu geçerli kurulum göndermeden hazır olamaz."
            )
        slot.ready = ready
        self._touch(session)

        if (
            ready
            and session.auto_start_when_ready
            and session.is_full
            and all(
                current.setup_submitted and current.ready
                for current in session.slots.values()
            )
        ):
            self.start(session_id)

    def lobby_snapshot(self, session_id: str) -> dict:
        session = self.get_session(session_id)
        return {
            "session_id": session_id,
            "combat_ruleset": "modules_v7",
            "status": session.engine.state.status.value,
            "countdown_remaining_ms": self.countdown_remaining_ms(session_id),
            "setup_required": session.setup_required,
            "auto_start_when_ready": session.auto_start_when_ready,
            "player_count": len(session.slots),
            "is_full": session.is_full,
            "players": [
                {
                    "player_id": slot.player_id,
                    "slot_index": slot.slot_index,
                    "connected": slot.connected,
                    "setup_submitted": slot.setup_submitted,
                    "ready": slot.ready,
                }
                for slot in sorted(
                    session.slots.values(),
                    key=lambda current: current.slot_index,
                )
            ],
        }

    def start(self, session_id: str) -> None:
        session = self.get_session(session_id)

        if not session.is_full:
            raise PvPSessionError(
                "PvP maçı başlamadan önce iki oyuncu gerekli."
            )

        if session.setup_required:
            not_ready = [
                slot.player_id
                for slot in session.slots.values()
                if not slot.setup_submitted or not slot.ready
            ]
            if not_ready:
                raise PvPSessionError(
                    "PvP maçı için iki oyuncunun da geçerli kurulumu ve hazır durumu gerekli."
                )

        # Matchmaking bots follow the opponent's submitted six-card deck,
        # not a saved preference which may belong to a different preset.
        # Setup is final here and no combat module has been deployed yet.
        if session.engine.state.status == BattleStatus.WAITING:
            self._sync_ai_progression(session)
            session.combat_starts_at = self.now_func() + self.countdown_seconds
        session.engine.start()
        self._touch(session)

    def _sync_ai_progression(self, session: PvPSession) -> None:
        state = session.engine.state
        for ai_player_id, reference_player_id in session.ai_level_reference_player_ids.items():
            if ai_player_id not in session.ai_player_ids:
                continue
            reference = state.players[reference_player_id]
            ai_player = state.players[ai_player_id]
            if reference.battle_pool is None or ai_player.battle_pool is None:
                raise PvPSessionError("AI seviye eşlemesi için iki oyuncunun da destesi gerekli.")
            deck = reference.battle_pool.module_definition_ids
            levels = state.player_upgrade_levels.get(reference_player_id, {})
            matched_level = max(0, min(14, round(
                sum(levels.get(module_id, 0) for module_id in deck) / len(deck)
            )))
            state.player_upgrade_levels[ai_player_id] = {
                module_id: matched_level
                for module_id in ai_player.battle_pool.module_definition_ids
            }
            # AI rakip, eşlendiği seviyede açılan yetenek eşiklerini de kullanır.
            state.player_module_talents[ai_player_id] = {
                module_id: default_ai_talents(module_id, MODULES[module_id]["rarity"], matched_level)
                for module_id in ai_player.battle_pool.module_definition_ids
                if module_id in MODULES
            }
            ai_player.core_level = reference.core_level
            from .core_talents_v5 import default_ai_skills
            paid_tiers={s.split('_')[0] for s in reference.core_skills}
            ai_player.core_skills=tuple(s for s in default_ai_skills(ai_player.core_type,ai_player.core_level) if s.split('_')[0] in paid_tiers)

    def submit_command(
        self,
        session_id: str,
        authenticated_player_id: str,
        command: BattleCommand,
    ) -> None:
        session = self.get_session(session_id)
        session.slot_for(authenticated_player_id)

        if command.player_id != authenticated_player_id:
            raise PvPSessionError(
                "Oyuncu başka bir oyuncu adına komut gönderemez."
            )

        if session.engine.state.status != BattleStatus.RUNNING:
            raise PvPSessionError(
                "Komut yalnızca çalışan PvP maçına gönderilebilir."
            )
        if self.countdown_remaining_ms(session_id) and command.kind != "forfeit_battle":
            raise PvPSessionError("Savaş başlangıç geri sayımı henüz tamamlanmadı.")

        if session.tutorial is not None:
            if not session.tutorial.handle_command(command):
                self._touch(session)
                return
        elif command.kind == TUTORIAL_ACK_COMMAND:
            # Yönetmensiz oturumda geç kalan onay motora girmez.
            return

        try:
            session.engine.enqueue_command(command)
        except ValueError as exc:
            raise PvPSessionError(str(exc)) from exc
        self._touch(session)

    def submit_local_command(
        self,
        session_id: str,
        player_id: str,
        command: BattleCommand,
        request_id: str | None,
    ) -> None:
        slot = self.get_session(session_id).slot_for(player_id)
        recent = slot.recent_local_command_ids
        if request_id is not None and request_id in recent:
            return
        self.submit_command(session_id, player_id, command)
        if request_id is not None:
            recent[request_id] = None
            if len(recent) > RECENT_LOCAL_COMMAND_LIMIT:
                del recent[next(iter(recent))]

    def submit_sequenced_command(
        self,
        session_id: str,
        authenticated_player_id: str,
        sequence: int,
        command: BattleCommand,
    ) -> None:
        session = self.get_session(session_id)
        slot = session.slot_for(authenticated_player_id)

        if sequence <= slot.last_command_sequence:
            raise PvPSessionError(
                "Eski veya tekrarlı PvP komut sıra numarası."
            )

        self.submit_command(
            session_id,
            authenticated_player_id,
            command,
        )
        slot.last_command_sequence = sequence

    def acknowledge_events(
        self,
        session_id: str,
        player_id: str,
        cursor: int,
    ) -> None:
        session = self.get_session(session_id)
        slot = session.slot_for(player_id)

        if cursor < slot.acknowledged_event_cursor:
            raise PvPSessionError(
                "Olay onay imleci geriye alınamaz."
            )
        if cursor > len(session.engine.state.events):
            raise PvPSessionError(
                "Olay onay imleci mevcut olay sayısını aşamaz."
            )

        slot.acknowledged_event_cursor = cursor
        self._touch(session)

    def final_result_payload(
        self,
        session_id: str,
        viewer_player_id: str,
    ) -> dict:
        session = self.get_session(session_id)
        session.slot_for(viewer_player_id)
        state = session.engine.state

        if state.status != BattleStatus.FINISHED:
            raise PvPSessionError(
                "PvP maçı henüz tamamlanmadı."
            )
        if session.result_delivery_pending:
            raise PvPSessionError("PvP maç sonucu hazırlanıyor.")

        return {
            "session_id": session_id,
            "viewer_player_id": viewer_player_id,
            "status": state.status.value,
            "winner_player_id": state.winner_player_id,
            "loser_player_id": state.loser_player_id,
            "is_draw": state.is_draw,
            "finish_reason": state.finish_reason,
            "finished_at_ms": state.finished_at_ms,
            "players": {
                player_id: {
                    "display_name": slot.display_name or player_id,
                    "rating": int(state.player_match_ratings.get(player_id, 0)),
                    "core_type": state.players[player_id].core_type,
                    "core_level": state.players[player_id].core_level,
                }
                for player_id, slot in session.slots.items()
            },
            "result_summary": self._result_summary_for_viewer(
                state.result_summary,
                viewer_player_id,
            ),
        }

    def reconnect_payload(
        self,
        session_id: str,
        player_id: str,
    ) -> dict:
        session = self.get_session(session_id)
        slot = session.slot_for(player_id)
        slot.connected = True
        self._touch(session)

        snapshot = self.snapshot(
            session_id,
            player_id,
        )
        event_page = self.events_since(
            session_id,
            player_id,
            slot.acknowledged_event_cursor,
        )

        return {
            "snapshot_revision": session.snapshot_revision,
            "snapshot": snapshot,
            "events": event_page["events"],
            "event_cursor": event_page["cursor"],
            "last_command_sequence": slot.last_command_sequence,
            "acknowledged_event_cursor": slot.acknowledged_event_cursor,
            "final_result": (
                self.final_result_payload(
                    session_id,
                    player_id,
                )
                if session.engine.state.status == BattleStatus.FINISHED and not session.result_delivery_pending
                else None
            ),
        }

    def step(self, session_id: str) -> None:
        session = self.get_session(session_id)
        if self.countdown_remaining_ms(session_id):
            return
        session.engine.step()
        if session.engine.state.status == BattleStatus.FINISHED and session.finished_at is None:
            session.finished_at = self.now_func()

    def snapshot(
        self,
        session_id: str,
        viewer_player_id: str,
    ) -> dict:
        session = self.get_session(session_id)
        session.slot_for(viewer_player_id)
        self._touch(session)
        state = session.engine.state

        players = {}
        for player_id in sorted(state.players):
            player = state.players[player_id]
            public_modules = []
            for module in sorted(
                player.modules.values(),
                key=lambda current: current.instance_id,
            ):
                if (
                    player_id != viewer_player_id
                    and module.status == ModuleStatus.RESERVE
                ):
                    continue

                brace_bond = impact_brace.bond_view(player, module, state.elapsed_ms)
                public_modules.append({
                    "instance_id": module.instance_id,
                    "definition_id": module.definition.id,
                    "name_tr": module.definition.name_tr,
                    "category": module.definition.combat_class,
                    "status": module.status.value,
                    "hp": module.hp,
                    "max_hp": module.definition.max_hp,
                    "x": (
                        module.position.x
                        if module.position is not None
                        else None
                    ),
                    "y": (
                        module.position.y
                        if module.position is not None
                        else None
                    ),
                    "current_cost": module.definition.current_cost,
                    "level": 1 + state.player_upgrade_levels.get(player_id, {}).get(module.definition.id, 0),
                    "operational": module_is_operational(module),
                    "debuffs": sorted(module.debuffs),
                    "signature_badges": module_signature_badges(
                        player, module, state.elapsed_ms
                    ),
                    **({"lock_aim": aim_view(module)} if is_aiming(module) else {}),
                    **({"impact_brace_bond": brace_bond} if brace_bond else {}),
                    **({"countershot_charge": countershot_cannon.status(module, state.elapsed_ms)}
                       if module.definition.id == countershot_cannon.IDENTITY else {}),
                })

            player_data = {
                "player_id": player_id,
                "display_name": session.slots[player_id].display_name or player_id,
                "rating": state.player_match_ratings.get(player_id, 0),
                "is_bot": player_id in session.ai_player_ids,
                "core_type": player.core_type,
                "slot_index": session.slots[player_id].slot_index,
                "connected": session.slots[player_id].connected,
                "setup_submitted": session.slots[player_id].setup_submitted,
                "ready": session.slots[player_id].ready,
                "modules": public_modules,
                "battle_pool_ids": (
                    list(player.battle_pool.module_definition_ids)
                    if player.battle_pool is not None
                    else None
                ),
                "module_capacity": session.engine.module_capacity_view(
                    player_id
                ),
                "cell_debris": session.engine.cell_debris_view(player_id),
            }

            # Ekonomi ve teklif gibi özel bilgiler yalnızca izleyenin kendisine açılır.
            if player_id == viewer_player_id:
                player_data.update(
                    {
                        "circuit_credits": player.circuit_credits,
                        "current": player.circuit_credits,
                        "damage_current_progress": round(player.damage_current_progress,2),
                        "damage_current_threshold": session.engine.circuit_credit_config.damage_current_threshold,
                        "damage_current_earned": player.damage_current_earned,
                        "current_bonus": {
                            "mode": "attack_defense_hp",
                            "damage": round(player.damage_current_progress,2),
                            "damage_threshold": session.engine.circuit_credit_config.damage_current_threshold,
                            "defense": round(player.defense_current_progress,2),
                            "defense_threshold": session.engine.circuit_credit_config.defense_current_threshold,
                            "passive_interval_ms": session.engine._current_regen_interval_ms(player_id),
                            "starting": session.engine.circuit_credit_config.starting_credits,
                        },
                        "core_contributions": dict(player.core_contributions),
                        "current_cap": session.engine.circuit_credit_config.maximum_current,
                        "current_regen_ms": session.engine._current_regen_interval_ms(player_id) - player.current_regen_remainder_ms,
                        "total_circuit_credits_earned": player.total_circuit_credits_earned,
                        "core_power": {
                            "id": player.core_type,
                            "charge": round(player.core_power_charge, 2),
                            "max_charge": 100,
                            "ready_threshold": core_power_threshold(player.core_type),
                            "ready": player.core_power_charge >= core_power_threshold(player.core_type),
                            "uses": player.core_power_uses,
                        },
                        "last_command_sequence": session.slots[player_id].last_command_sequence,
                        "acknowledged_event_cursor": session.slots[player_id].acknowledged_event_cursor,
                    }
                )

            players[player_id] = player_data

        director = session.tutorial
        return {
            "session_id": session_id,
            "combat_ruleset": "modules_v7",
            "tutorial": (
                director.view()
                if director is not None and viewer_player_id == director.player_id
                else None
            ),
            "match_type": state.match_type,
            "match_label_tr": {
                "arena_ai": "Arena Savaşı",
                "team_tournament": "Takım Turnuvası",
                "ranked_pvp": "Dereceli PvP",
                "unranked_ai": "Derecesiz AI",
                "tutorial_training": "Eğitim Savaşı",
                "local_test": "Yerel Test",
                "random_deck_event": "Rastgele Deste",
                "pve_expedition": "Devre Seferi",
                "lock_trial": "Kilit Denemesi",
                "brace_trial": "Payanda Denemesi",
                "countershot_trial": "Karşı Atış Denemesi",
                "deck_relay": "Deste Bayrağı",
                "signal_line": "Sinyal Hattı",
                current_storm.MATCH_TYPE: "Akım Fırtınası",
            }.get(state.match_type, state.match_type),
            **({"current_storm": {**current_storm.phase_at(state.elapsed_ms), "pulse_ms": current_storm.PULSE_MS}}
               if state.match_type == current_storm.MATCH_TYPE and state.status == BattleStatus.RUNNING else {}),
            "season_id": state.season_id,
            "ranked_eligible": state.ranked_eligible,
            "normalized": state.normalized,
            "viewer_player_id": viewer_player_id,
            "status": state.status.value,
            "result_delivery_pending": session.result_delivery_pending,
            "tick": state.tick,
            "snapshot_revision": session.snapshot_revision,
            "elapsed_ms": state.elapsed_ms,
            "countdown_remaining_ms": self.countdown_remaining_ms(session_id),
            "winner_player_id": state.winner_player_id,
            "loser_player_id": state.loser_player_id,
            "is_draw": state.is_draw,
            "finish_reason": state.finish_reason,
            "finished_at_ms": state.finished_at_ms,
            "result_summary": self._result_summary_for_viewer(
                state.result_summary,
                viewer_player_id,
            ),
            "players": players,
        }

    def countdown_remaining_ms(self, session_id: str) -> int:
        session = self.get_session(session_id)
        if session.engine.state.status != BattleStatus.RUNNING:
            return 0
        return max(0, ceil((session.combat_starts_at - self.now_func()) * 1000))

    def events_since(
        self,
        session_id: str,
        viewer_player_id: str,
        cursor: int = 0,
    ) -> dict:
        session = self.get_session(session_id)
        session.slot_for(viewer_player_id)
        self._touch(session)

        if cursor < 0:
            raise PvPSessionError(
                "Olay imleci negatif olamaz."
            )

        events = session.engine.state.events
        return {
            "from_cursor": cursor,
            "cursor": len(events),
            "snapshot_revision": session.snapshot_revision,
            "events": [
                {**visible_event, "cursor": index + 1}
                for index, event in enumerate(events[cursor:], start=cursor)
                if (
                    visible_event
                    := self._event_for_viewer(
                        event,
                        viewer_player_id,
                    )
                ) is not None
            ],
        }

    @staticmethod
    def _result_summary_for_viewer(
        result_summary: dict,
        viewer_player_id: str,
    ) -> dict:
        sanitized = deepcopy(result_summary)
        for player_id, summary in sanitized.items():
            if player_id == viewer_player_id or not isinstance(summary, dict):
                continue
            for field_name in PRIVATE_RESULT_FIELDS:
                summary.pop(field_name, None)
            if isinstance(summary.get('core_contributions'),dict):summary['core_contributions'].pop('current',None)
        return sanitized

    def _event_for_viewer(
        self,
        event,
        viewer_player_id: str,
    ) -> dict | None:
        owner_player_id = event.data.get("player_id")
        if event.type=='core_contribution' and event.data.get('contribution_kind')=='current' and owner_player_id!=viewer_player_id:return None
        if (
            event.type in OWNER_ONLY_EVENT_TYPES
            and owner_player_id != viewer_player_id
        ):
            return None

        # Most combat payloads contain only scalar values. A new outer dict is
        # sufficient there; nested payloads still require independent copies.
        # Never deep-copy a private event that will not be sent to this viewer.
        data = (
            dict(event.data)
            if all(type(value) in _IMMUTABLE_EVENT_VALUE_TYPES for value in event.data.values())
            else deepcopy(event.data)
        )

        if event.type in {"core_power_activated", "core_power_used"} and owner_player_id != viewer_player_id:
            data.pop("request_id", None)
            data.pop("charge", None)
            if isinstance(data.get('effects'),list):data['effects']=[x for x in data['effects'] if x.get('kind')!='current']
        if event.type == "battle_finished" and isinstance(data.get("summary"), dict):
            data["summary"] = self._result_summary_for_viewer(
                data["summary"],
                viewer_player_id,
            )

        return {
            "type": event.type,
            "at_ms": event.at_ms,
            "data": data,
        }

    def delete_session(self, session_id: str) -> bool:
        return self._sessions.pop(session_id, None) is not None

    def cleanup_expired_sessions(self) -> tuple[str, ...]:
        now = self.now_func()
        expired: list[str] = []
        for session_id, session in tuple(self._sessions.items()):
            status = session.engine.state.status
            if status == BattleStatus.FINISHED:
                finished_at = session.finished_at or session.last_activity_at
                should_expire = now - finished_at >= self.finished_ttl_seconds
            elif status == BattleStatus.WAITING:
                should_expire = now - session.last_activity_at >= self.waiting_ttl_seconds
            else:
                any_connected = not session.polling_only and any(slot.connected for slot in session.slots.values())
                should_expire = (
                    not any_connected
                    and now - session.last_activity_at >= (session.disconnected_ttl_seconds or self.disconnected_ttl_seconds)
                )
            if should_expire:
                self._sessions.pop(session_id, None)
                expired.append(session_id)
        return tuple(expired)

    def active_session_ids(self) -> tuple[str, ...]:
        return tuple(self._sessions)

    def _touch(self, session: PvPSession) -> None:
        session.last_activity_at = self.now_func()

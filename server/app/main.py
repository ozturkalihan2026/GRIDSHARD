from __future__ import annotations

from datetime import datetime, timezone
from copy import deepcopy
from uuid import uuid4
import asyncio
from contextlib import asynccontextmanager, contextmanager
from functools import wraps
from inspect import signature
import hashlib
import base64
import logging
import secrets
import time
import os
import json
import re
from pathlib import Path
from threading import Lock, RLock
from typing import Literal
from urllib.parse import parse_qs, urlencode, urlsplit

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request, Response, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .production_config import environment_secret, production_endpoints
from . import current_storm_event, daily_challenge, mirror_circuit_event, pve_expedition, random_deck_event, reward_choices, shop_offers, shop_transactions
from .postgres_reward_entitlements import PostgresRewardEntitlements
from .reward_entitlements import RewardEntitlementError
from .reward_definitions import RewardDefinitionError
from .competition_control import (
    competition_eligible,
    configured_start,
    first_season_bots,
    launch_status,
    minimum_participants,
    owner_account,
    player_features_eligible,
    ranking_eligible,
)
from .competition_cycle import weekly_cycle
from .client_compatibility import health_release_fields
from .season_entitlements import additional_chest_count, origin_for as season_premium_origin, reward_for as earned_season_reward
from .postgres_economic_operations import PostgresEconomicOperations, EconomicOperationConflict
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.websockets import WebSocketDisconnect
from pydantic import BaseModel, Field, StrictInt

from .auth import (
    AuthenticationError,
    JsonIdentityRepository,
    ParticipantAuthService,
    load_or_create_signing_key,
)
from .platform_services import PlatformService, PlatformServiceError
from .store_refund_policy import CURRENCIES, publisher_error_correction, publisher_error_verified, refund_effect
from .premium_reward_recovery import (
    PremiumRecoveryError, PremiumPolicyAcknowledgementRequired, policy_from_environment,
    cutover_from_environment, policy_for_purchase, active_reward_snapshot, record_reward_delta,
    publisher_error_correction as premium_publisher_error_correction,
    apply_publisher_error_correction as apply_premium_publisher_error_correction,
)
from .review_access import ReviewAccessService, load_review_config, review_access_router
from .native_oauth import NATIVE_AUTH_TARGETS, asset_links, native_return_url
from .postgres_platform import PostgresPlatformService
from .postgres_social_transactions import PostgresSocialTransactionRepository, SocialTransactionError
from .postgres_social_runtime import PostgresSocialRuntime, social_operation_id
from .postgres_account_erasure import PostgresAccountErasure
from .persistent_state import PersistentState
from .postgres_battle_results import PostgresBattleResults
from .postgres_worker_guard import PostgresWorkerGuard
from .push_delivery import PushSender
from .json_schema_migrations import apply_json_store_migrations, json_store_paths
from .clean_install import (
    ensure_clean_postgres_installation,
    ensure_clean_runtime_directory,
    require_runtime_store_path,
    runtime_data_directory,
)
from .product_analytics import (
    ProductAnalyticsService, ProductAnalyticsError, ProductAnalyticsStorageError,
    EVENT_DIMENSIONS, RETENTION_DAYS,
)
from .postgres_product_analytics import PostgresProductAnalyticsService
from .analytics_operations import after_commit as analytics_after_commit, defer_measurement, MeasurementDispatcher
from .analytics_runner import ObservedPvPTickRunner
from .liveops_control import paused as new_content_paused, paused_sources
from .liveops_calendar import load_calendar

paused_sources()
load_calendar()
from .display_names import DisplayNameError
from .account_export import build_personal_export
from .postgres_repository import (
    PostgresIdentityRepository,
    PostgresPlayerDataRepository,
    PostgresPool,
)
from .runtime_coordination import RuntimeCoordinator
from .client_address import client_address

from .game.pvp_session import (
    PvPSessionError,
    PvPSessionService,
)
from .game.models import BattleCommand, BattleStatus
from .game.ai_archetypes import (
    AI_ARCHETYPE_IDS,
    get_ai_archetype,
    normalize_ai_archetype_id,
)
from .game import current_storm
from . import brace_trial_event, breakpoint_event, countershot_trial_event, deck_relay_event, eight_deployments_event, gate_daily, gate_defense_event, lock_trial_event, mastery_progress, signal_line_event, team_shared_goal
from .game.breakpoint import BreakpointBattle
from .game.eight_deployments import FORMATIONS as EIGHT_FORMATIONS, PLAYER_DECK as EIGHT_DECK, EightDeploymentsBattle
from .game.lock_trial import PLAYER_DECK as LOCK_TRIAL_DECK, LockTrialBattle
from .game.season12_events import CountershotTrial, DeckRelayBattle, RELAY_DECKS, TRIAL_DECK as COUNTERSHOT_TRIAL_DECK
from .game.brace_trial import PLAYER_DECK as BRACE_TRIAL_DECK, BraceTrialBattle
from .game.signal_line import PLAYER_DECK as SIGNAL_LINE_DECK, SignalLineBattle
from .game.gate_defense import DEFENSE as GATE_DEFENSE, GateDefenseBattle, merge_level
from .game.catalog_view import (
    build_module_catalog_view,
)
from .game.pvp_protocol import PVP_PROTOCOL_VERSION
from .game.pvp_setup import InitialModulePlacement, PvPSetupPayload
from .game.pvp_websocket import PvPWebSocketAdapter
from .game.pvp_runner import PvPTickRunner
from .game.tutorial import (
    TUTORIAL_ENEMY_DECK, TUTORIAL_PLAYER_DECK, TUTORIAL_SCRIPT_VERSION, TutorialDirector,
)
from .safe_chat import team_description_text, visible_message
from .match_accounting import TUTORIAL_TRAINING_MATCH_TYPE
from .version import VERSION, LEGACY_HEALTH_VERSION, LEGACY_RELEASE_VERSION
from .release_updates import active_update_notices
from .release_announcements import system_inbox_announcements, pending_announcement, can_acknowledge, version_key
from .season_transition_notices import active_season_transition_notices
from .weekly_event_calendar import activity_periods, activity_window, introduced
from .cosmetic_releases import period_reward
from .player_profile import (
    PlayerProfileError,
    PlayerProfileService,
    SEASON_PREMIUM_REWARD_TRACK,
    SEASON_REWARD_TRACK,
    season_descriptor,
)
from .meta_progression import (
    CORE_TYPES,
    MetaProgressionError,
    MetaProgressionService,
)
from .arena_canon import (
    BOTS,
    LEAGUE_FLOOR_RATING,
    rank_stage_for_rating,
    rating_on_current_scale,
)
from .season_competition import (
    DAILY_META_DEFINITIONS,
    LEADERBOARD_PRIZES,
    TEAM_PRIZES,
    WEEKLY_PRIZES,
    build_events_view,
    daily_meta_by_id,
    daily_meta_catalog_view,
    daily_meta_for_seed,
    weekly_standings,
    first_season_ai_teams,
)
from .team_tournament import (
    MINIMUM_REWARD_POINTS as TEAM_TOURNAMENT_MINIMUM_POINTS,
    SESSION_PREFIX as TEAM_TOURNAMENT_SESSION_PREFIX,
    build_team_tournament_view,
    locate_leg as locate_team_tournament_leg,
    period_id_for as team_tournament_period_id,
    period_id_of_leg as team_tournament_period_of_leg,
    player_open_leg as team_tournament_open_leg,
    registration_open as team_tournament_registration_open,
    tournament_calendar as team_tournament_calendar,
)
from .player_statistics import (
    PlayerStatisticsService,
)
from .player_settings import (
    PlayerSettingsError,
    PlayerSettingsService,
    analytics_enabled,
)
from .matchmaking import (
    TEAM_SUPPLY_MATCH_PREFIX,
    MatchmakingEntry,
    MatchmakingError,
    MatchmakingPair,
    MatchmakingService,
    RedisMatchmakingService,
)
from .player_progression import (
    PlayerProgressionError,
    PlayerProgressionService,
)
from .store_catalog import (
    STORE_PROVIDERS,
    StoreError,
    ad_test_mode_enabled,
    mark_ad_view_claimed,
    mark_purchase_consumed,
    process_purchase,
    product_by_id,
    purchase_test_mode_enabled,
    record_verified_ad_view,
    restore_refunded_purchase,
    revoke_purchase,
    store_account_token,
    store_product_id,
    store_refund_message,
    store_view,
    verified_ad_view_for_battle,
    verify_ad_view,
)
from .store_verification import ADMOB_REJECTION_REASONS, StoreVerificationError, StoreVerifiers
from .ad_rollout import AdRollout
from .store_reconciliation import StoreReconciler
from .reward_delivery import MAILBOX_AREA_LIMIT, collect_chest, mailbox_messages, premium_origin, queue_purchase_notice
from .player_data_store import (
    JsonFilePlayerDataRepository,
    PlayerDataStoreError,
    PlayerDataStoreService,
)
from .telemetry import (
    InMemoryTelemetryService,
    JsonFileTelemetryRepository,
    TelemetryError,
    TelemetryEvent,
)
from .postgres_telemetry import PostgresTelemetryRepository

from .static_files import (
    NoCacheStaticFiles,
    ProductionStaticFiles,
    client_directory,
)

from .battle_pool_presets import (
    BattlePoolPresetError,
    BattlePoolPresetService,
    JsonBattlePoolPresetRepository,
)
from .postgres_battle_pool_presets import PostgresBattlePoolPresetRepository
from .team_service import (
    JsonTeamRepository,
    REQUEST_POLICY as TEAM_REQUEST_POLICY,
    TEAM_APPEARANCE_OPTIONS,
    TEAM_MIN_TROPHY_OPTIONS,
    TEAM_PRIZE_APPEARANCE_KEYS,
    TeamService,
    TeamServiceError,
    team_appearance,
    team_appearance_for_seed,
    team_appearance_unlocked,
)
from .postgres_team import PostgresTeamRepository

SERVER_DATA_DIR = (
    Path(__file__).resolve()
    .parent.parent
    / "data"
)
RUNTIME_MODE = os.environ.get("GRIDSHARD_RUNTIME_MODE", "development").strip().lower()
if RUNTIME_MODE not in {"development", "production"}:
    raise RuntimeError(
        "GRIDSHARD_RUNTIME_MODE yalnız development veya production olabilir."
    )
RUNTIME_STRICT = RUNTIME_MODE == "production"
DATABASE_URL = environment_secret("DATABASE_URL", os.environ) or None
REDIS_URL = environment_secret("REDIS_URL", os.environ) or None

if RUNTIME_STRICT and not DATABASE_URL:
    raise RuntimeError("Üretim modunda DATABASE_URL zorunludur.")
if RUNTIME_STRICT and urlsplit(DATABASE_URL).password == "gridshard-local-only":
    raise RuntimeError("Üretimde örnek PostgreSQL parolası kullanılamaz.")
if RUNTIME_STRICT and not REDIS_URL:
    raise RuntimeError("Üretim modunda REDIS_URL zorunludur.")
if RUNTIME_STRICT and not environment_secret("GRIDSHARD_AUTH_SIGNING_KEY", os.environ):
    raise RuntimeError("Üretim modunda GRIDSHARD_AUTH_SIGNING_KEY zorunludur.")

RUNTIME_DATA_DIR = runtime_data_directory(SERVER_DATA_DIR, RUNTIME_MODE, os.environ)
PRODUCTION_ENDPOINTS = production_endpoints(os.environ) if RUNTIME_STRICT else None
RUNTIME_STORE_PATHS = json_store_paths(
    RUNTIME_DATA_DIR, postgres=DATABASE_URL is not None,
)
for _store_path in RUNTIME_STORE_PATHS.values():
    require_runtime_store_path(_store_path, RUNTIME_DATA_DIR, RUNTIME_MODE)
ACTIVE_JSON_STORE_PATHS = {
    key: value for key, value in RUNTIME_STORE_PATHS.items()
    if not (RUNTIME_STRICT and key in {"platform_state", "teams", "battle_pool_presets", "telemetry"})
}


def _runtime_path(env_name: str, filename: str) -> Path:
    return require_runtime_store_path(
        Path(os.environ.get(env_name, str(RUNTIME_DATA_DIR / filename))),
        RUNTIME_DATA_DIR, RUNTIME_MODE,
    )

postgres_pool = PostgresPool(DATABASE_URL) if DATABASE_URL else None
postgres_worker_guard = PostgresWorkerGuard(postgres_pool) if RUNTIME_STRICT else None
# JSON depoları okunmadan önce bekleyen dosya şema göçleri uygulanır;
# değişmiş, zinciri bozuk veya bilinmeyen göç geçmişi açılışı durdurur.
# Üretimde mevcut veriyi dönüştüren göç otomatik uygulanmaz; operatör
# sunucu dururken tools/json_schema_migrate.py up çalıştırır.
if not RUNTIME_STRICT:
    apply_json_store_migrations(ACTIVE_JSON_STORE_PATHS, auto_apply=True)
runtime_coordinator = RuntimeCoordinator(
    REDIS_URL,
    strict=RUNTIME_STRICT,
)


async def _runtime_worker_lease_loop() -> None:
    # Never let cleanup, a slow projection or the persistent-state lock starve
    # the fencing lease. Database advisory ownership remains mandatory too.
    while True:
        await asyncio.sleep(5.0)
        if RUNTIME_STRICT:
            try:
                await runtime_coordinator.renew_worker()
                await asyncio.wait_for(asyncio.to_thread(postgres_worker_guard.check), timeout=5.0)
            except Exception:
                runtime_coordinator._lease_lost = True
                logging.getLogger(__name__).error("Worker ownership lost; API disabled until restart")
                await pvp_tick_runner.stop_all()
                for connection in list(pvp_websocket_adapter.registry.connections.values()):
                    if connection.connected:
                        try:
                            await pvp_websocket_adapter.disconnect(connection.connection_id, close_code=1013)
                        except Exception:
                            pass
                return


async def _runtime_maintenance_loop() -> None:
    last_analytics_prune = 0.0
    last_competition_settlement = 0.0
    while True:
        await asyncio.sleep(5.0)
        if RUNTIME_STRICT and not runtime_coordinator.owns_worker:
            return
        try:
            await _runtime_maintenance_pass()
        except Exception as exc:
            # One stale transport/session must not kill all future maintenance.
            # Log only a category, never request URLs/tokens or player payloads.
            logging.getLogger(__name__).warning("Runtime maintenance will retry (%s)", type(exc).__name__)
        if time.monotonic() - last_competition_settlement >= 60:
            try:
                await asyncio.to_thread(_scheduled_gate_daily_pass)
            except Exception:
                logging.getLogger(__name__).warning("Daily Gate Defense closing will retry")
            try:
                await asyncio.to_thread(_scheduled_first_season_pass)
                await asyncio.to_thread(_scheduled_followup_pass)
                last_competition_settlement = time.monotonic()
            except Exception:
                logging.getLogger(__name__).warning("Scheduled competition closing will retry")
        if time.monotonic() - last_analytics_prune >= 3600:
            last_analytics_prune = time.monotonic()
            try:
                await asyncio.to_thread(product_analytics_service.prune_expired)
                await asyncio.to_thread(product_analytics_service.measurement_heartbeat)
            except Exception:
                logging.getLogger(__name__).warning("Product analytics retention cleanup will retry")


async def _runtime_maintenance_pass() -> None:
    if RUNTIME_STRICT:
        try:
            await asyncio.to_thread(_recover_pending_battle_results)
        except Exception:
            logging.getLogger(__name__).warning("Pending battle results require retry")
    await pvp_websocket_adapter.sweep_connection_health()
    expired_session_ids = pvp_service.cleanup_expired_sessions()
    for session_id in expired_session_ids:
        await pvp_tick_runner.discard_session(session_id)
        await runtime_coordinator.delete_session(session_id)
    if runtime_coordinator.redis is None:
        matchmaking_service.cleanup_expired()
    else:
        await redis_matchmaking_service.cleanup_expired()
    for session_id in pvp_service.active_session_ids():
        state = pvp_service.get_session(session_id).engine.state
        await runtime_coordinator.touch_session(
            session_id, ttl_seconds=360, player_ids=tuple(state.players),
            status=state.status.value, websocket_base_url=MATCHMAKING_PUBLIC_WS_BASE_URL,
        )
    await runtime_coordinator.local_limiter.cleanup()


async def _push_delivery_loop(stop: asyncio.Event):
    # Sağlayıcı çağrısı savaş tick döngüsünden ayrı iş parçacığında yapılır.
    while not stop.is_set():
        try:
            processed = await asyncio.to_thread(platform_service.process_push_once)
        except Exception:
            # İstek URL'si/istisna loglanmaz: APNs URL'si cihaz belirtecini taşır.
            logging.getLogger(__name__).warning("Push outbox unavailable; retrying without exposing payloads")
            processed = False
        try:
            await asyncio.wait_for(stop.wait(), timeout=.25 if processed else 5)
        except asyncio.TimeoutError:
            pass


async def _store_reconciliation_loop(stop: asyncio.Event):
    delay = min(60.0, STORE_RECONCILE_INTERVAL_SECONDS)
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=delay)
            return
        except asyncio.TimeoutError:
            pass
        if RUNTIME_STRICT and not (runtime_coordinator.owns_worker and postgres_worker_guard.held):
            return
        try:
            await asyncio.to_thread(
                store_reconciler.run_once,
                should_stop=lambda: stop.is_set() or (
                    RUNTIME_STRICT
                    and not (runtime_coordinator.owns_worker and postgres_worker_guard.held)
                ),
            )
        except Exception:
            logging.getLogger(__name__).warning("Store refund reconciliation failed; retrying at the next interval")
        delay = STORE_RECONCILE_INTERVAL_SECONDS


@asynccontextmanager
async def application_lifespan(_app: FastAPI):
    global telemetry_service
    maintenance_task = None
    worker_lease_task = None
    push_stop = asyncio.Event()
    push_task = None
    reconcile_stop = asyncio.Event()
    reconcile_task = None
    try:
        from .free_economy_rewards import cutover
        cutover()  # Reject an invalid 2.5 rollout before accepting mutations.
        if postgres_pool is not None:
            await asyncio.to_thread(postgres_pool.open)
            if RUNTIME_STRICT:
                await asyncio.to_thread(postgres_worker_guard.acquire)
                installation_id = await asyncio.to_thread(
                    ensure_clean_postgres_installation, postgres_pool
                )
                await asyncio.to_thread(
                    ensure_clean_runtime_directory, RUNTIME_DATA_DIR, installation_id
                )
                await asyncio.to_thread(
                    apply_json_store_migrations, ACTIVE_JSON_STORE_PATHS, auto_apply=False
                )
                telemetry_service = InMemoryTelemetryService(
                    repository=telemetry_repository,
                    max_events=TELEMETRY_MEMORY_MAX_EVENTS,
                )
        await runtime_coordinator.open()
        worker_lease_task = asyncio.create_task(_runtime_worker_lease_loop(), name="runtime-worker-lease")
        if RUNTIME_STRICT:
            await asyncio.to_thread(_postgres_social_runtime().close_sessions, stale_boot=True)
            await asyncio.to_thread(_recover_pending_battle_results)
        # GRIDSHARD_PUSH_ENABLED=1 değilse gönderici kapalıdır, bağlantı açmaz.
        platform_service.push_sender = PushSender.from_environment()
        push_task = asyncio.create_task(_push_delivery_loop(push_stop))
        maintenance_task = asyncio.create_task(_runtime_maintenance_loop(), name="runtime-maintenance")
        if STORE_RECONCILE_INTERVAL_SECONDS and store_reconciler.enabled():
            reconcile_task = asyncio.create_task(_store_reconciliation_loop(reconcile_stop))
        yield
    finally:
        try:
            push_stop.set()
            reconcile_stop.set()
            if push_task is not None:
                # Süren sınırlı HTTP çağrısı bitmeden istemci kapatılmaz.
                await push_task
            if reconcile_task is not None:
                await reconcile_task
            platform_service.push_sender.close()
        finally:
            try:
                for task in (maintenance_task, worker_lease_task):
                    if task is not None:
                        task.cancel()
                        try:
                            await task
                        except asyncio.CancelledError:
                            pass
            finally:
                try:
                    await pvp_tick_runner.stop_all()
                finally:
                    try:
                        await runtime_coordinator.close()
                    finally:
                        try:
                            if postgres_worker_guard is not None:
                                await asyncio.to_thread(postgres_worker_guard.release)
                        finally:
                            if postgres_pool is not None:
                                await asyncio.to_thread(postgres_pool.close)


app = FastAPI(
    title="GRIDSHARD PvP Gateway",
    version=VERSION,
    lifespan=application_lifespan,
)
if PRODUCTION_ENDPOINTS:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[PRODUCTION_ENDPOINTS[2], "127.0.0.1", "localhost"], www_redirect=False)


CORS_ORIGINS = tuple(
    origin.strip()
    for origin in os.environ.get("GRIDSHARD_CORS_ORIGINS", "").split(",")
    if origin.strip()
)
if CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(CORS_ORIGINS),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

AUTH_IDENTITY_PATH = Path(
    os.environ.get(
        "GRIDSHARD_AUTH_IDENTITY_PATH",
        str(RUNTIME_DATA_DIR / "player_identities.json"),
    )
)
AUTH_KEY_PATH = Path(
    os.environ.get(
        "GRIDSHARD_AUTH_KEY_PATH",
        str(RUNTIME_DATA_DIR / ".auth_signing_key"),
    )
)
participant_auth_service = ParticipantAuthService(
    (
        PostgresIdentityRepository(postgres_pool)
        if postgres_pool is not None
        else JsonIdentityRepository(AUTH_IDENTITY_PATH)
    ),
    load_or_create_signing_key(AUTH_KEY_PATH),
    access_token_ttl_seconds=int(
        os.environ.get("GRIDSHARD_ACCESS_TOKEN_TTL_SECONDS", "3600")
    ),
)
_platform_options = {
    "expose_codes": os.environ.get(
        "GRIDSHARD_DEV_EXPOSE_VERIFICATION_CODES", "0" if RUNTIME_STRICT else "1"
    ).strip().lower() in {"1", "true", "yes", "on"},
    "web_base_url": os.environ.get(
        "GRIDSHARD_PUBLIC_WEB_URL",
        "http://127.0.0.1:8000",
    ),
}
platform_service = (
    PostgresPlatformService(postgres_pool, path=RUNTIME_STORE_PATHS["platform_state"], **_platform_options)
    if RUNTIME_STRICT else PlatformService(RUNTIME_STORE_PATHS["platform_state"], **_platform_options)
)


def auth_is_required() -> bool:
    return RUNTIME_STRICT or os.environ.get("GRIDSHARD_AUTH_REQUIRED", "1").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }


PROTECTED_PLAYER_PREFIXES = (
    "/participants/",
    "/player-data/",
    "/matchmaking",
    "/settings/",
    "/progression/",
    "/post-match/",
    "/statistics/",
    "/profile/",
    "/public-profiles/",
    "/team-profiles/",
    "/teams",
    "/social/",
    "/accounts/",
    "/notifications/",
    "/players/",
    "/events",
    "/local-ai/",
    "/pvp/",
    "/store/",
    "/analytics/",
    # İstemci bu öneke zaten belirteç ekler (client/src/auth-session.js).
    "/telemetry/",
)


def _path_claimed_player_id(path: str) -> str | None:
    segments = [segment for segment in path.split("/") if segment]
    if not segments:
        return None
    if segments[0] in {"participants", "player-data", "settings", "statistics", "profile", "social", "accounts", "notifications", "store"}:
        return segments[1] if len(segments) > 1 else None
    if segments[0] == "matchmaking" and len(segments) > 1 and segments[1] != "join":
        return segments[1]
    if segments[0] in {"progression", "post-match"} and len(segments) > 2:
        return segments[-1]
    if segments[0] == "teams" and len(segments) > 2 and segments[1] == "player":
        return segments[2]
    return None


@app.middleware("http")
async def require_participant_authentication(request: Request, call_next):
    path = request.url.path
    if RUNTIME_STRICT and runtime_coordinator.strict and (
        not runtime_coordinator.owns_worker or not postgres_worker_guard.held
    ) and path != "/health":
        return JSONResponse(status_code=503, content={"detail": "Savaş sunucusu yeniden başlatılmayı bekliyor."})
    protected = any(path.startswith(prefix) for prefix in PROTECTED_PLAYER_PREFIXES)
    if not auth_is_required() or not protected or request.method == "OPTIONS":
        return await call_next(request)

    try:
        token = participant_auth_service.bearer_token(
            request.headers.get("authorization")
        )
        def verify_identity():
            identity = participant_auth_service.verify_access_token(token)
            if platform_service.token_is_revoked(identity.player_id, identity.token_id):
                raise AuthenticationError("Bu cihaz oturumu sonlandırılmış.")
            review_access_service.assert_identity_allowed(identity)
            parts = path.split("/")
            if len(parts) > 3 and parts[1] == "accounts" and parts[3] in {"oauth", "play-games", "verification"}:
                review_access_service.assert_external_login_allowed(identity.player_id)
            return identity
        # Identity and revocation reads use PostgreSQL in production. Do not
        # stall every battle socket/tick on the event loop while they run.
        identity = await asyncio.to_thread(verify_identity)
    except AuthenticationError as exc:
        return JSONResponse(
            status_code=401,
            content={"detail": str(exc)},
            headers={"WWW-Authenticate": "Bearer"},
        )

    claimed_player_ids: set[str] = set()
    path_player_id = _path_claimed_player_id(path)
    if path_player_id:
        claimed_player_ids.add(path_player_id)
    query_player_id = request.query_params.get("player_id")
    if query_player_id:
        claimed_player_ids.add(query_player_id)
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        # İçerik türüne bakılmaz: FastAPI gövdeyi `application/json` dışındaki
        # JSON türlerinde de (`application/vnd.api+json`, büyük harfli yazım)
        # çözer. Yalnız `application/json` denetlenirken başka türle gönderilen
        # gövdedeki `player_id` denetimden kaçıyordu.
        try:
            raw_body = await request.body()
            body = json.loads(raw_body) if raw_body else {}
        except (ValueError, RecursionError):
            body = {}
        claimed_body_player_id = body.get("player_id") if isinstance(body, dict) else None
        if claimed_body_player_id is not None:
            # Dize olmayan değer hiçbir oyuncuyla eşleşmez; istek reddedilir.
            claimed_player_ids.add(
                claimed_body_player_id if isinstance(claimed_body_player_id, str) else ""
            )

    if any(player_id != identity.player_id for player_id in claimed_player_ids):
        return JSONResponse(
            status_code=403,
            content={"detail": "Başka bir oyuncu adına işlem yapılamaz."},
        )
    await runtime_coordinator.touch_player(identity.player_id)

    request.state.authenticated_player_id = identity.player_id
    request.state.authenticated_token_id = identity.token_id
    return await call_next(request)


def _rate_limit_policy(path: str) -> tuple[str, int, int] | None:
    if path in {"/auth/session", "/auth/provider-session",
                "/auth/play-games/recovery/start", "/auth/play-games/recovery/complete"} or (
        path.startswith("/accounts/") and path.endswith(("/play-games/start", "/play-games/complete"))
    ):
        return ("auth", 10, 60)
    if path.startswith("/account-recovery/"):
        return ("recovery", 5, 60)
    if path.endswith("/commands") or path == "/matchmaking/join":
        return ("commands", 30, 1)
    if path.endswith("/snapshot"):
        return ("snapshots", 30, 1)
    if any(path.startswith(prefix) for prefix in PROTECTED_PLAYER_PREFIXES):
        return ("player_api", 120, 60)
    return None


# Belirteç istemeyen kapsamlar: anahtar istemci adresidir ve toplam da
# sınırlıdır (kapsam -> toplam sınırın ortam değişkeni ve varsayılanı).
UNAUTHENTICATED_RATE_SCOPES = {
    "auth": ("GRIDSHARD_AUTH_GLOBAL_RATE_LIMIT", 240),
    "recovery": ("GRIDSHARD_RECOVERY_GLOBAL_RATE_LIMIT", 30),
}


def _global_rate_limit(scope: str) -> int:
    variable, default = UNAUTHENTICATED_RATE_SCOPES[scope]
    try:
        return max(1, int(os.environ.get(variable, str(default))))
    except ValueError:
        return default


@app.middleware("http")
async def apply_rate_limit(request: Request, call_next):
    if os.environ.get("GRIDSHARD_RATE_LIMIT_REQUIRED", "1").strip().lower() in {
        "0",
        "false",
        "no",
        "off",
    }:
        return await call_next(request)
    policy = _rate_limit_policy(request.url.path)
    if policy is None or request.method == "OPTIONS":
        return await call_next(request)
    scope, limit, window_seconds = policy
    authorization = request.headers.get("authorization", "")
    address = client_address(request.client.host if request.client else None, request.headers)
    # Giriş ve kurtarma uçları belirteç istemez: başlıktaki değer anahtar
    # olursa her istek yeni kova açar ve sınır işlemez. Bu kapsamlarda anahtar
    # istemci adresidir.
    unauthenticated_scope = scope in UNAUTHENTICATED_RATE_SCOPES
    identity_key = (
        hashlib.sha256(authorization.encode("utf-8")).hexdigest()[:20]
        if authorization and not unauthenticated_scope
        else address
    )
    decision = await runtime_coordinator.rate_limit(
        scope,
        identity_key,
        limit=limit,
        window_seconds=window_seconds,
    )
    if decision.allowed and unauthenticated_scope:
        # Giriş, cihaz sırrı için pahalı bir özet hesaplar; çok adresli bir
        # saldırı savaş döngüsüyle aynı işlemciyi tüketmesin (ya da kurtarma
        # kodunu denemesin) diye toplam da sınırlıdır.
        ceiling = await runtime_coordinator.rate_limit(
            f"{scope}_global",
            "all",
            limit=_global_rate_limit(scope),
            window_seconds=window_seconds,
        )
        if not ceiling.allowed:
            decision = ceiling
    headers = {
        "X-RateLimit-Limit": str(decision.limit),
        "X-RateLimit-Remaining": str(decision.remaining),
    }
    if not decision.allowed:
        headers["Retry-After"] = str(decision.retry_after_seconds)
        return JSONResponse(
            status_code=429,
            content={"detail": "İstek hızı sınırı aşıldı; daha sonra yeniden deneyin."},
            headers=headers,
        )
    response = await call_next(request)
    response.headers.update(headers)
    return response

CLIENT_DIR = client_directory(
    Path(__file__).resolve().parents[2],
    production=RUNTIME_STRICT,
    override=os.environ.get("GRIDSHARD_CLIENT_DIR", ""),
)

pvp_service = PvPSessionService(countdown_seconds=3.0)
pvp_websocket_adapter = PvPWebSocketAdapter(
    pvp_service,
    background_broadcasts=True,
    silent_timeout_seconds=float(
        os.environ.get("GRIDSHARD_PVP_SILENT_TIMEOUT_SECONDS", "12")
    ),
    grace_period_seconds=float(
        os.environ.get("GRIDSHARD_PVP_GRACE_PERIOD_SECONDS", "30")
    ),
)
player_statistics_service = PlayerStatisticsService()
player_profile_service = PlayerProfileService()
meta_progression_service = MetaProgressionService()
player_progression_service = PlayerProgressionService(
    player_profile_service,
    meta_progression_service,
)
player_progression_service.weekly_active = lambda moment: _events_view(moment)["weekly_tournament"]["status"] == "active"
DEFAULT_TELEMETRY_PATH = (
    RUNTIME_DATA_DIR
    / "web_test_telemetry.json"
)
TELEMETRY_PATH = Path(
    os.environ.get(
        "RELAY_TELEMETRY_PATH",
        str(DEFAULT_TELEMETRY_PATH),
    )
)
TELEMETRY_MAX_EVENTS = int(
    os.environ.get(
        "RELAY_TELEMETRY_MAX_EVENTS",
        "50000",
    )
)

telemetry_repository = (
    PostgresTelemetryRepository(postgres_pool, max_events=TELEMETRY_MAX_EVENTS)
    if RUNTIME_STRICT else JsonFileTelemetryRepository(
        TELEMETRY_PATH, max_events=TELEMETRY_MAX_EVENTS,
    )
)
# Canlı kipte olaylar yalnız bellekte tutulur ve kimse okumaz; küçük bir
# pencere yeter. Geliştirmede sınırı depo belirler.
TELEMETRY_MEMORY_MAX_EVENTS = max(
    1,
    int(os.environ.get("GRIDSHARD_TELEMETRY_MEMORY_MAX_EVENTS", "5000")),
)
telemetry_service = InMemoryTelemetryService(
    repository=None if RUNTIME_STRICT else telemetry_repository,
    max_events=TELEMETRY_MEMORY_MAX_EVENTS if RUNTIME_STRICT else None,
)

def process_completed_pvp_battle(state) -> None:
    storm = state.match_type == current_storm.MATCH_TYPE
    mirror = state.match_type == mirror_circuit_event.MATCH_TYPE
    if storm and current_storm_event.admitted_day(state.battle_id) is None:
        return
    if mirror and mirror_circuit_event.admitted_period(state.battle_id) is None:
        return
    breakpoint_run = state.match_type == breakpoint_event.MATCH_TYPE
    if breakpoint_run and breakpoint_event.admitted_period(state.battle_id) is None:
        return
    eight_run = state.match_type == eight_deployments_event.MATCH_TYPE
    if eight_run and eight_deployments_event.admitted_period(state.battle_id) is None:
        return
    lock_run = state.match_type == lock_trial_event.MATCH_TYPE
    if lock_run and lock_trial_event.admitted_period(state.battle_id) is None:
        return
    brace_run = state.match_type == brace_trial_event.MATCH_TYPE
    if brace_run and brace_trial_event.admitted_period(state.battle_id) is None:
        return
    season12_event = _SEASON12_FIXED_EVENTS.get(state.match_type)
    if season12_event and season12_event.admitted_period(state.battle_id) is None:
        return
    signal_run = state.match_type == signal_line_event.MATCH_TYPE
    if signal_run and signal_line_event.admitted_period(state.battle_id) is None:
        return
    if RUNTIME_STRICT:
        _process_durable_battle_result(state)
        return
    # /local-ai/sessions uses local-ai-<uuid> for isolated test battles.
    # Matchmaking fallback uses local-ai-match-<uuid> and must complete the
    # normal statistics/progression/post-match pipeline.
    if state.match_type == "local_test":
        telemetry_service.ingest_finished_battle(
            state
        )
        return
    if state.match_type == random_deck_event.MATCH_TYPE:
        with REWARD_INBOX_LOCK:
            _settle_random_deck_battle(state, state.account_player_ids[0])
        return
    if storm:
        with PERSISTENT_STATE.lock:
            _settle_current_storm(state, state.account_player_ids[0], player_profile_service.now())
        return
    if mirror:
        with PERSISTENT_STATE.lock:
            _settle_mirror_circuit(state, state.account_player_ids[0], player_profile_service.now())
        return
    if state.match_type == gate_defense_event.MATCH_TYPE:
        with PERSISTENT_STATE.lock:
            _settle_gate_defense(state, state.account_player_ids[0])
        return
    if breakpoint_run:
        with PERSISTENT_STATE.lock:
            _settle_breakpoint(state, state.account_player_ids[0])
        return
    if eight_run:
        with PERSISTENT_STATE.lock:
            _settle_eight_deployments(state, state.account_player_ids[0])
        return
    if lock_run:
        with PERSISTENT_STATE.lock:
            _settle_lock_trial(state, state.account_player_ids[0])
        return
    if brace_run:
        with PERSISTENT_STATE.lock:
            _settle_brace_trial(state, state.account_player_ids[0])
        return
    if season12_event:
        with PERSISTENT_STATE.lock:
            _settle_season12_event(state, state.account_player_ids[0], player_profile_service.now())
        return
    if signal_run:
        with PERSISTENT_STATE.lock:
            _settle_signal_line(state, state.account_player_ids[0])
        return
    if state.match_type == pve_expedition.MATCH_TYPE:
        with PERSISTENT_STATE.lock:
            _settle_expedition_battle(state, state.account_player_ids[0])
        return

    # The first tournament match of a new four-week period replaces the
    # previous contribution counters. Queue the closed-period reward before
    # that authoritative progression write happens.
    if state.match_type == "team_tournament":
        for account_player_id in (
            state.account_player_ids
            if state.account_player_ids
            else tuple(state.players)
        ):
            try:
                _settle_competition_rewards(str(account_player_id))
            except Exception:
                pass

    player_statistics_service.process_finished_battle(
        state
    )
    progression_applied=player_progression_service.process_finished_battle(
        state
    )
    if progression_applied:_record_engineer_choices(state,player_profile_service.now())
    telemetry_service.ingest_finished_battle(
        state
    )
    if state.match_type == "team_tournament":
        try:
            _record_team_tournament_leg(state)
        except Exception:
            # Sonuç yazılamasa da maç kapanır; giriş uç noktası bitmiş oturumu
            # gördüğünde sonucu yeniden yazmayı dener.
            pass

    # Social and team-training invitations are one-shot entry points.  Close
    # them at the authoritative terminal transition so a finished arena can
    # never be re-entered from either social surface.
    try:
        battle_session_id = str(getattr(state, "battle_id", "") or "")
        _complete_social_battle_invites(battle_session_id)
        team_service.complete_training_challenge(battle_session_id)
    except Exception:
        # Progression/statistics must not fail because a legacy social record
        # cannot be reconciled; the read models also backfill this state.
        pass

    account_player_ids = (
        state.account_player_ids
        if state.account_player_ids
        else tuple(state.players)
    )
    _record_season_five_battle(state, account_player_ids, player_profile_service.now())
    for player_id in account_player_ids:
        persist_player_data(
            player_id
        )

    analytics_mode = (
        "team" if state.match_type == "team_tournament"
        else "friend" if state.match_type in {"friend", "social_friend", "team_training"}
        else "training" if state.match_type in {"local_test", TUTORIAL_TRAINING_MATCH_TYPE}
        else "arena"
    )
    duration_ms = int(state.finished_at_ms if state.finished_at_ms is not None else state.elapsed_ms)
    duration_bucket = "under_60s" if duration_ms < 60_000 else "60_179s" if duration_ms < 180_000 else "180s_plus"
    for player_id in account_player_ids:
        result = "draw" if state.is_draw else "win" if player_id == state.winner_player_id else "loss"
        request_id = hashlib.sha256(f"product:battle:{state.battle_id}:{player_id}".encode("utf-8")).hexdigest()[:32]
        try:
            product_analytics_service.record(
                player_id, "battle_completed",
                {"result": result, "mode": analytics_mode, "duration": duration_bucket},
                request_id=request_id, client=False,
            )
        except Exception:
            # İsteğe bağlı analitik savaşın otoriter sonucunu değiştiremez.
            logging.getLogger(__name__).warning("Product analytics battle record failed", exc_info=True)

    for player_id in account_player_ids:
        _observe_battle_completed(state,player_id)

    player_ids=tuple(state.players)
    if player_ids:
        matchmaking_service.clear_match(
            player_ids[0]
        )
        if _redis_matchmaking_enabled():
            asyncio.get_running_loop().create_task(
                redis_matchmaking_service.clear_match(
                    player_ids[0]
                )
            )

async def _finish_battle_off_thread(state):
    await asyncio.to_thread(process_completed_pvp_battle, state)
    if state.players and state.match_type not in {
        random_deck_event.MATCH_TYPE, pve_expedition.MATCH_TYPE, current_storm.MATCH_TYPE, mirror_circuit_event.MATCH_TYPE,
        breakpoint_event.MATCH_TYPE, eight_deployments_event.MATCH_TYPE, lock_trial_event.MATCH_TYPE,
        brace_trial_event.MATCH_TYPE, signal_line_event.MATCH_TYPE, *_SEASON12_FIXED_EVENTS,
    }:
        await _matchmaking_clear_match(next(iter(state.players)))


def _observe_battle_started(session):
    state=session.engine.state
    if state.match_type not in {'ranked_pvp','arena_ai',TUTORIAL_TRAINING_MATCH_TYPE}:
        return
    flow='training' if state.match_type==TUTORIAL_TRAINING_MATCH_TYPE else 'arena'
    opponent='ai' if session.ai_player_ids else 'human'
    owners=state.account_player_ids or tuple(p for p in state.players if p not in session.ai_player_ids)
    for owner in owners:
        _queue_product_measurement(owner,'journey_transition',{'step':'battle_started','flow':flow,'opponent':opponent},state.battle_id)
        _queue_product_measurement(owner,'journey_transition',{'step':'changed_deck_battle_started','flow':flow,'opponent':opponent},state.battle_id)


def _observe_battle_completed(state,owner):
    if state.match_type not in {'ranked_pvp','arena_ai',TUTORIAL_TRAINING_MATCH_TYPE}:
        return
    try:
        session=pvp_service.get_session(state.battle_id)
        opponent='ai' if session.ai_player_ids else 'human'
    except PvPSessionError:
        # Missing session context is not guessed from an "arena" label.
        _product_measurement_loss()
        return
    _queue_product_measurement(owner,'journey_transition',{
        'step':'battle_completed','flow':'training' if state.match_type==TUTORIAL_TRAINING_MATCH_TYPE else 'arena',
        'opponent':opponent,'completion':'normal' if state.finish_reason in {'core_destroyed','simultaneous_core_destroyed'} else 'forfeit',
    },state.battle_id)


pvp_tick_runner = ObservedPvPTickRunner(
    pvp_service,
    pvp_websocket_adapter,
    match_finished_callback=(
        _finish_battle_off_thread
    ),
    match_started_callback=_observe_battle_started,
)
player_settings_service = PlayerSettingsService()

DEFAULT_PLAYER_DATA_PATH = (
    RUNTIME_DATA_DIR
    / "web_test_players.json"
)
PLAYER_DATA_PATH = Path(
    os.environ.get(
        "RELAY_PLAYER_DATA_PATH",
        str(DEFAULT_PLAYER_DATA_PATH),
    )
)

player_data_repository = (
    PostgresPlayerDataRepository(postgres_pool)
    if postgres_pool is not None
    else JsonFilePlayerDataRepository(
        PLAYER_DATA_PATH
    )
)
_analytics_options = (
    _runtime_path("GRIDSHARD_PRODUCT_ANALYTICS_PATH", "product_analytics.json"),
    participant_auth_service.signing_key,
    # İzin tek başına yetmez; yaş sorusuna yetişkin yanıtı da gerekir.
    lambda player_id: bool(
        (snapshot := player_data_repository.load(player_id))
        and analytics_enabled(snapshot.settings)
        and competition_eligible(player_id)
    ),
)
product_analytics_service = (
    PostgresProductAnalyticsService(postgres_pool, *_analytics_options)
    if RUNTIME_STRICT else ProductAnalyticsService(*_analytics_options)
)


def _product_measurement(player_id,event_type,dimensions,identity=None,epoch=None):
    if event_type=='cohort_started':
        return product_analytics_service.begin_cohort(player_id,dimensions['category'])
    if event_type=='journey_transition':
        return product_analytics_service.transition(player_id,**dimensions,transition_id=identity or '',_epoch=epoch)
    token=hashlib.sha256(f'{product_analytics_service._subject(player_id)}:{event_type}:{identity}'.encode()).hexdigest()[:32] if identity else None
    return product_analytics_service.record(player_id,event_type,dimensions,request_id=token,client=False,_epoch=epoch)


def _product_measurement_loss():
    product_analytics_service._measurement_write_failed=True


product_measurement_dispatcher=MeasurementDispatcher(_product_measurement,_product_measurement_loss)


def _queue_product_measurement(player_id,event_type,dimensions,identity=None):
    try:
        if RUNTIME_STRICT and PERSISTENT_STATE.active:
            _product_measurement_loss();return
        if not player_id or not analytics_enabled(player_settings_service.get_or_create(player_id).to_view()):
            return
        if event_type=='cohort_started':
            _product_measurement(player_id,event_type,dimensions,identity)
            return
        product_measurement_dispatcher.submit(player_id,event_type,dimensions,identity,product_analytics_service._measurement_epoch)
    except Exception:_product_measurement_loss()
DEFAULT_BATTLE_POOL_PRESET_PATH = (
    PLAYER_DATA_PATH.with_name(
        "web_test_battle_pool_presets.json"
    )
)
BATTLE_POOL_PRESET_PATH = Path(
    os.environ.get(
        "RELAY_BATTLE_POOL_PRESET_PATH",
        str(
            DEFAULT_BATTLE_POOL_PRESET_PATH
        ),
    )
)
battle_pool_preset_repository = (
    PostgresBattlePoolPresetRepository(postgres_pool)
    if RUNTIME_STRICT else JsonBattlePoolPresetRepository(BATTLE_POOL_PRESET_PATH)
)
battle_pool_preset_service = (
    BattlePoolPresetService(
        battle_pool_preset_repository
    )
)


DEFAULT_TEAM_DATA_PATH = PLAYER_DATA_PATH.with_name(
    "web_test_teams.json"
)
TEAM_DATA_PATH = Path(
    os.environ.get(
        "RELAY_TEAM_DATA_PATH",
        str(DEFAULT_TEAM_DATA_PATH),
    )
)
team_repository = (
    PostgresTeamRepository(postgres_pool)
    if RUNTIME_STRICT else JsonTeamRepository(TEAM_DATA_PATH)
)
team_service = TeamService(team_repository)

player_data_store_service = PlayerDataStoreService(
    profile_service=player_profile_service,
    statistics_service=player_statistics_service,
    settings_service=player_settings_service,
    repository=player_data_repository,
)
matchmaking_service = MatchmakingService(
    now_func=time.monotonic
)
MATCHMAKING_INSTANCE_ID = (
    os.environ.get("GRIDSHARD_INSTANCE_ID", "").strip()
    or f"gridshard-{uuid4().hex}"
)
MATCHMAKING_PUBLIC_WS_BASE_URL = os.environ.get(
    "GRIDSHARD_PUBLIC_WS_BASE_URL",
    "",
).strip()
redis_matchmaking_service = RedisMatchmakingService(
    lambda: runtime_coordinator.redis,
    # Simulations are intentionally not restored after process loss. A new
    # boot must never route players to a ready match from the former RAM owner.
    namespace=(f"{runtime_coordinator.namespace}:boot:{runtime_coordinator.owner_id}" if RUNTIME_STRICT else runtime_coordinator.namespace),
    instance_id=MATCHMAKING_INSTANCE_ID,
    websocket_base_url=MATCHMAKING_PUBLIC_WS_BASE_URL,
)
MATCHMAKING_AI_FALLBACK_SECONDS = 10
# Normal PvP searches for a fair human opponent first. AI-only remains an
# explicit operations/test override; guided tutorial battles still use AI.
MATCHMAKING_AI_ONLY = os.environ.get(
    "GRIDSHARD_MATCHMAKING_AI_ONLY",
    "0",
).strip().lower() in {"1", "true", "yes", "on"}
PURCHASE_TEST_MODE = purchase_test_mode_enabled(RUNTIME_STRICT)
SEASON_PASS_REFUND_POLICY = policy_from_environment()
SEASON_PASS_REFUND_CUTOVER_MS = cutover_from_environment(SEASON_PASS_REFUND_POLICY)
AD_TEST_MODE = ad_test_mode_enabled(RUNTIME_STRICT)
STORE_VERIFIERS = StoreVerifiers.from_environment()
AD_ROLLOUT = AdRollout.from_environment()


def _store_reconcile_interval_seconds() -> float:
    raw = os.environ.get("GRIDSHARD_STORE_RECONCILE_INTERVAL_SECONDS", "").strip()
    try:
        value = float(raw) if raw else 1800.0
    except ValueError:
        raise RuntimeError("GRIDSHARD_STORE_RECONCILE_INTERVAL_SECONDS saniye cinsinden sayı olmalıdır.") from None
    if value <= 0:
        return 0.0
    return max(value, 300.0)


STORE_RECONCILE_INTERVAL_SECONDS = _store_reconcile_interval_seconds()
DAILY_META_ROLL_LOCK = Lock()
SOCIAL_LOCK = RLock()
RUNTIME_BOOT_ID = uuid4().hex
REWARD_INBOX_LOCK = Lock()
PERSISTENT_STATE = PersistentState()
ECONOMIC_OPERATIONS = frozenset({
    "claim_reward_inbox_item", "claim_player_arena_reward", "claim_player_operator_title_reward", "upgrade_player_collection_module",
    "claim_player_progression_gift_chest", "open_player_progression_chest",
    "open_all_available_player_progression_chests", "buy_store_chest", "claim_battle_ad_reward",
    "unlock_player_core_skill", "upgrade_player_core", "choose_player_module_talent",
    "reset_player_module_talents", "claim_daily_mission_reward", "claim_login_period_reward",
    "claim_season_tier_reward", "claim_premium_season_tier_reward", "claim_season_mission_reward",
    "claim_player_reward_choice",
    "purchase_player_shop_offer",
})


def _replay_economic_operation(player_id, outcome):
    profile = _team_member_profile(player_id)
    layout = outcome["layout"]
    if layout == "meta":
        response = {"meta_progression": meta_progression_service.view(profile)}
    elif layout == "inbox":
        response = _reward_inbox_view(profile)
    elif layout == "engagement":
        response = {**profile.to_view(), "tier_advanced": None}
    else:
        response = {}
    if outcome["with_profile"]:
        response["profile"] = profile.to_view()
    response.update(outcome["receipts"])
    response["replayed"] = True
    if isinstance(response.get("receipt"), dict):
        response["receipt"] = {**response["receipt"], "replayed": True}
    return response


@contextmanager
def _persistent_operation(player_ids=()):
    if not RUNTIME_STRICT:
        yield
        return
    with PERSISTENT_STATE.operation(
        pool=postgres_pool, store=player_data_store_service, platform=platform_service,
        teams=team_service, social_lock=SOCIAL_LOCK, player_ids=player_ids,
        safety_check=_require_worker_ownership,
    ):
        yield


def _require_worker_ownership():
    if RUNTIME_STRICT and runtime_coordinator.strict and (
        not runtime_coordinator.owns_worker or not postgres_worker_guard.held
    ):
        raise HTTPException(status_code=503, detail="Worker sahipliği kaybedildi; yeniden başlatma gerekir.")


def persistent_operation(function):
    """Explicit sync-handler boundary; do not decorate async/provider I/O."""
    parameters = signature(function)

    @wraps(function)
    def guarded(*args, **kwargs):
        arguments = parameters.bind(*args, **kwargs).arguments
        player_ids = [arguments.get("player_id")]
        request = arguments.get("request")
        if isinstance(request, BaseModel):
            player_ids.extend(getattr(request, name, None) for name in (
                "player_id", "target_player_id", "requester_id", "member_id", "applicant_id",
            ))
        with PERSISTENT_STATE.lock, _pending_results_barrier(), _persistent_operation(player_ids):
            actor_id = arguments.get("player_id") or getattr(request, "player_id", None)
            if (RUNTIME_STRICT and runtime_coordinator.strict and actor_id
                and function.__name__ not in {"create_participant_auth_session", "create_provider_auth_session"}
                and player_data_repository.load(actor_id) is None):
                raise HTTPException(status_code=401, detail="Oyuncu hesabı artık mevcut değil.")
            kind = function.__name__
            request_id = getattr(request, "request_id", None)
            economic = RUNTIME_STRICT and kind in ECONOMIC_OPERATIONS and actor_id and request_id
            if not economic:
                return function(*args, **kwargs)
            payload = {key: value.model_dump(mode="json", exclude={"request_id"}) if isinstance(value, BaseModel) else value
                       for key, value in arguments.items()}
            # FastAPI supplies optional query defaults; legacy receipt hashes
            # must remain identical while v7 and mailbox clients coexist.
            if payload.get("chest_delivery") == "":
                payload.pop("chest_delivery")
            receipts = PostgresEconomicOperations(postgres_pool)
            try:
                key, previous = receipts.begin(actor_id, request_id, kind, payload)
            except EconomicOperationConflict as exc:
                if kind == 'purchase_player_shop_offer':
                    raise shop_offers.ShopOfferError('purchase_request_conflict', str(exc)) from exc
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            if previous is not None:
                return _replay_economic_operation(actor_id, previous)
            response = function(*args, **kwargs)
            layout = ("meta" if "meta_progression" in response else "inbox" if kind == "claim_reward_inbox_item"
                      else "engagement" if kind.startswith(("claim_daily_", "claim_login_", "claim_season_", "claim_premium_")) else "basic")
            receipts.complete(actor_id, key, response, layout)
            return response

    observed=analytics_after_commit(guarded,_queue_product_measurement)
    # Preserve the existing business-handler introspection contract; the
    # production callable still executes both persistence and observation.
    observed.__wrapped__=function
    return observed


@contextmanager
def _pending_results_barrier():
    # A failed result may not be overtaken by a season rollover, prize claim
    # or another economic mutation. Nested helpers are already in the UOW.
    if RUNTIME_STRICT and not PERSISTENT_STATE.active:
        _drain_pending_battle_results()
    yield


def _choice_repository():
    return PostgresRewardEntitlements(postgres_pool) if RUNTIME_STRICT else None


def _record_engineer_choices(state,moment):
    if not reward_choices.economy.enabled(moment):return
    for owner in state.account_player_ids or tuple(state.players):
        reward_choices.record_battle(player_profile_service.get_or_create(owner),state,moment=moment,
            secret=participant_auth_service.signing_key,repository=_choice_repository())


def _settle_random_deck_battle(state, player_id):
    profile = _team_member_profile(player_id)
    return random_deck_event.settle(profile, state, lambda: persist_player_data(player_id))


def _settle_expedition_battle(state, player_id, completed_at=None):
    profile = _team_member_profile(player_id)
    return pve_expedition.settle(profile, state, completed_at=completed_at or player_profile_service.now(),
                                 persist=lambda: persist_player_data(player_id))


def _settle_current_storm(state, player_id, completed_at):
    profile = _team_member_profile(player_id)
    result = current_storm_event.settle(profile, state, completed_at, lambda: persist_player_data(player_id))
    team_shared_goal.record(team_service, state, completed_at)
    return result


def _settle_mirror_circuit(state, player_id, completed_at):
    profile = _team_member_profile(player_id)
    return mirror_circuit_event.settle(profile, state, completed_at, lambda: persist_player_data(player_id))


def _settle_gate_defense(state, player_id, completed_at=None):
    profile = _team_member_profile(player_id)
    receipt = gate_defense_event.settle(profile, state, lambda: persist_player_data(player_id))
    if competition_eligible(player_id):
        gate_daily.record(team_service, profile, state, completed_at or player_profile_service.now())
    return receipt


def _settle_breakpoint(state, player_id):
    profile = _team_member_profile(player_id)
    return breakpoint_event.settle(profile, state, lambda: persist_player_data(player_id))


def _settle_eight_deployments(state, player_id):
    profile = _team_member_profile(player_id)
    return eight_deployments_event.settle(profile, state, lambda: persist_player_data(player_id))


def _settle_lock_trial(state, player_id):
    profile = _team_member_profile(player_id)
    return lock_trial_event.settle(profile, state, lambda: persist_player_data(player_id))


_SEASON12_FIXED_EVENTS = {event.MATCH_TYPE: event for event in (countershot_trial_event, deck_relay_event)}


def _settle_season12_event(state, player_id, completed_at):
    profile = _team_member_profile(player_id)
    def persist():
        persist_player_data(player_id)
    if state.match_type == deck_relay_event.MATCH_TYPE:
        return deck_relay_event.settle(profile, state, completed_at, persist)
    return countershot_trial_event.settle(profile, state, persist)


def _settle_brace_trial(state, player_id):
    profile = _team_member_profile(player_id)
    return brace_trial_event.settle(profile, state, lambda: persist_player_data(player_id))


def _settle_signal_line(state, player_id):
    profile = _team_member_profile(player_id)
    return signal_line_event.settle(profile, state, lambda: persist_player_data(player_id))


def _record_season_five_battle(state, account_ids, completed_at):
    if state.match_type in {"arena_ai", "ranked_pvp"}:
        team_shared_goal.record(team_service, state, completed_at)
        for owner in account_ids:
            mastery_progress.observe(_team_member_profile(owner), state, completed_at)


def _process_durable_battle_result(state, *, replaying=False) -> None:
    if state.match_type == "local_test":
        telemetry_service.ingest_finished_battle(state)
        return
    ledger = PostgresBattleResults(postgres_pool)
    account_ids = tuple(state.account_player_ids or tuple(state.players))
    with PERSISTENT_STATE.lock:
        _require_worker_ownership()
        if not replaying:
            _drain_pending_battle_results()
        # This commit precedes the grant transaction. A failure afterwards
        # leaves a recoverable pending intention, not partially awarded players.
        if ledger.record_terminal(state) == "aborted":
            return
        try:
            with _persistent_operation(account_ids):
                entry = ledger.lock(state.battle_id)
                if entry["status"] == "pending":
                    if any(player_data_repository.load(owner) is None for owner in account_ids):
                        ledger.abort(state.battle_id, "participant_missing")
                        return  # Never resurrect a deleted account from a battle.
                    if state.match_type == random_deck_event.MATCH_TYPE:
                        receipt = _settle_random_deck_battle(state, account_ids[0])
                        ledger.apply(state.battle_id, {account_ids[0]: {"event_reward": receipt}})
                        return
                    if state.match_type == pve_expedition.MATCH_TYPE:
                        checkpoint = _settle_expedition_battle(state, account_ids[0], entry['completed_at'])
                        ledger.apply(state.battle_id, {account_ids[0]: {"expedition_result": checkpoint}})
                        return
                    if state.match_type == current_storm.MATCH_TYPE:
                        reward = _settle_current_storm(state, account_ids[0], entry["completed_at"])
                        ledger.apply(state.battle_id, {account_ids[0]: {"event_reward": reward}})
                        return
                    if state.match_type == mirror_circuit_event.MATCH_TYPE:
                        reward = _settle_mirror_circuit(state, account_ids[0], entry["completed_at"])
                        ledger.apply(state.battle_id, {account_ids[0]: {"event_reward": reward}})
                        return
                    if state.match_type == gate_defense_event.MATCH_TYPE:
                        receipt = _settle_gate_defense(state, account_ids[0], entry["completed_at"])
                        ledger.apply(state.battle_id, {account_ids[0]: {'event_reward': receipt}})
                        return
                    if state.match_type == breakpoint_event.MATCH_TYPE:
                        receipt = _settle_breakpoint(state, account_ids[0])
                        ledger.apply(state.battle_id, {account_ids[0]: {'event_reward': receipt}})
                        return
                    if state.match_type == eight_deployments_event.MATCH_TYPE:
                        receipt = _settle_eight_deployments(state, account_ids[0])
                        ledger.apply(state.battle_id, {account_ids[0]: {'event_reward': receipt}})
                        return
                    if state.match_type == lock_trial_event.MATCH_TYPE:
                        receipt = _settle_lock_trial(state, account_ids[0])
                        ledger.apply(state.battle_id, {account_ids[0]: {'event_reward': receipt}})
                        return
                    if state.match_type == brace_trial_event.MATCH_TYPE:
                        receipt = _settle_brace_trial(state, account_ids[0])
                        ledger.apply(state.battle_id, {account_ids[0]: {'event_reward': receipt}})
                        return
                    if state.match_type in _SEASON12_FIXED_EVENTS:
                        receipt = _settle_season12_event(state, account_ids[0], entry['completed_at'])
                        ledger.apply(state.battle_id, {account_ids[0]: {'event_reward': receipt}})
                        return
                    if state.match_type == signal_line_event.MATCH_TYPE:
                        receipt = _settle_signal_line(state, account_ids[0])
                        ledger.apply(state.battle_id, {account_ids[0]: {'event_reward': receipt}})
                        return
                    # Memory deduplication is not the authority. Clear this
                    # battle only; the durable locked ledger decides replay.
                    _forget_pending_battle_projection(state.battle_id)
                    with player_profile_service.settlement_time(entry["completed_at"]):
                        player_statistics_service.process_finished_battle(state)
                        player_progression_service.process_finished_battle(
                            state, completed_at=entry["completed_at"],
                        )
                        _record_engineer_choices(state,entry['completed_at'])
                        _record_season_five_battle(state, account_ids, entry["completed_at"])
                        if state.match_type == "team_tournament":
                            _record_team_tournament_leg(state)
                        _complete_social_battle_invites(state.battle_id)
                        team_service.complete_training_challenge(state.battle_id)
                        for owner in account_ids:
                            persist_player_data(owner)
                    ledger.apply(state.battle_id, {
                        owner: player_progression_service.player_result(state.battle_id, owner)
                        for owner in account_ids
                    })
        except BaseException:
            _forget_pending_battle_projection(state.battle_id)
            raise
        if state.match_type in {random_deck_event.MATCH_TYPE, pve_expedition.MATCH_TYPE, current_storm.MATCH_TYPE,
                                mirror_circuit_event.MATCH_TYPE, gate_defense_event.MATCH_TYPE,
                                breakpoint_event.MATCH_TYPE, eight_deployments_event.MATCH_TYPE,
                                lock_trial_event.MATCH_TYPE, brace_trial_event.MATCH_TYPE, signal_line_event.MATCH_TYPE, *_SEASON12_FIXED_EVENTS}:
            return
        # Optional observability is separate from authoritative economic state.
        # Repository event IDs are stable and permit later retry without grants.
        try:
            telemetry_service.ingest_finished_battle(state)
            mode = "team" if state.match_type == "team_tournament" else "friend" if state.match_type in {"friend_battle", "team_training"} else "training" if state.match_type == TUTORIAL_TRAINING_MATCH_TYPE else "arena"
            duration = int(state.finished_at_ms if state.finished_at_ms is not None else state.elapsed_ms)
            bucket = "under_60s" if duration < 60_000 else "60_179s" if duration < 180_000 else "180s_plus"
            for owner in account_ids:
                product_analytics_service.record(
                    owner, "battle_completed",
                    {"result": "draw" if state.is_draw else "win" if state.winner_player_id == owner else "loss",
                     "mode": mode, "duration": bucket},
                    request_id=hashlib.sha256(f"product:battle:{state.battle_id}:{owner}".encode()).hexdigest()[:32],
                    client=False,
                )
        except Exception:
            logging.getLogger(__name__).warning("Committed battle observability unavailable", exc_info=True)
        for owner in account_ids:
            _observe_battle_completed(state,owner)
    if state.players:
        matchmaking_service.clear_match(next(iter(state.players)))


def _forget_pending_battle_projection(battle_id):
    player_statistics_service._processed_battle_ids.discard(battle_id)
    player_progression_service._processed_battle_ids.discard(battle_id)
    player_progression_service._results_by_battle_id.pop(battle_id, None)


def _drain_pending_battle_results():
    with PERSISTENT_STATE.lock:
        while True:
            pending = PostgresBattleResults(postgres_pool).pending()
            if not pending:
                return
            for state in pending:
                _process_durable_battle_result(state, replaying=True)


def _recover_pending_battle_results():
    # Failed first writes may still be recoverable from a finished RAM session;
    # persisted pending results also survive complete loss of that RAM state.
    _drain_pending_battle_results()
    for session in list(pvp_service._sessions.values()):
        if session.engine.state.status == BattleStatus.FINISHED:
            _process_durable_battle_result(session.engine.state)


def persist_player_data(
    player_id: str,
) -> None:
    if RUNTIME_STRICT:
        PERSISTENT_STATE.require_touched(player_id)
    player_data_store_service.save_player(
        player_id
    )
    if RUNTIME_STRICT:
        PERSISTENT_STATE.saved(player_id)


@persistent_operation
def attach_player_progression_to_session(
    session_id: str,
    player_id: str,
) -> None:
    profile = player_profile_service.get_or_create(player_id)
    session = pvp_service.get_session(session_id)
    if session.engine.state.match_type == "arena_ai":
        team_shared_goal.admit(team_service, session.engine.state, player_id, player_profile_service.now(),
                               dedicated=session_id.startswith(TEAM_SUPPLY_MATCH_PREFIX))
    session.engine.state.player_upgrade_levels[player_id] = dict(profile.module_upgrade_levels)
    session.engine.state.player_match_ratings[player_id] = profile.rating
    battle_player = session.engine.state.players[player_id]
    battle_player.core_type = profile.selected_core_type
    battle_player.core_level = 1 + profile.core_upgrade_levels.get(profile.selected_core_type, 0)
    battle_player.core_skills = profile.core_skills.get(profile.selected_core_type, ())
    battle_player.selected_battle_emoji_id = profile.selected_battle_emoji_id
    battle_player.battle_emoji_ids = profile.available_battle_emoji_ids
    # Çekirdek türü CAN'ı değiştirmez; motor seviyeye bağlı ortak CAN'ı uygular.
    session.engine.state.player_module_talents[player_id] = {k: dict(v) for k, v in profile.module_talents.items()}
    today = daily_meta_catalog_view()["day"]
    session.engine.state.player_daily_meta_ids[player_id] = (
        profile.daily_meta_id
        if profile.daily_meta_day == today and daily_meta_by_id(profile.daily_meta_id)
        else ""
    )
    from .arena_canon import LEGACY_STARTER_DECK_IDS, unlocked_module_ids
    # Eski paketin gömülü başlangıç destesi yeni hesapta da savaşa girebilir.
    session.engine.state.player_unlocked_modules[player_id] = tuple(dict.fromkeys((
        *unlocked_module_ids(
            max(profile.rating, profile.highest_rating), profile.legacy_module_unlocks
        ),
        *LEGACY_STARTER_DECK_IDS,
    )))


def player_data_persistence_health() -> dict:
    return (
        player_data_repository
        .health()
    )


def telemetry_persistence_health() -> dict:
    return (
        telemetry_repository
        .health()
    )


class CreateSessionRequest(BaseModel):
    session_id: str
    auto_start_when_ready: bool = False


class JoinSessionRequest(BaseModel):
    player_id: str

class InitialModuleRequest(BaseModel):
    instance_id: str
    definition_id: str
    x: int
    y: int

class SetupSessionRequest(BaseModel):
    player_id: str
    battle_pool_ids: list[str]
    initial_modules: list[InitialModuleRequest]

class ReadySessionRequest(BaseModel):
    player_id: str
    ready: bool = True


class ExpeditionStartRequest(BaseModel):
    restart_from: str | None = None


class ExpeditionRouteRequest(BaseModel):
    route: str


class ExpeditionRewardRequest(BaseModel):
    model_config = {"extra": "forbid"}
    option_id: str | None = None


class CurrentStormRewardRequest(BaseModel):
    model_config = {"extra": "forbid"}
    option_id: str


class ExpeditionEncounterRequest(BaseModel):
    run_id: str
    node_id: str


class LocalAiBattleStartRequest(BaseModel):
    player_id: str
    battle_pool_ids: list[str]
    initial_modules: list[InitialModuleRequest] | None = None
    ai_archetype: str = "balanced"
    deck_lab: bool = False
    random_deck: bool = False
    expedition: ExpeditionEncounterRequest | None = None
    current_storm: bool = False
    mirror_circuit: bool = False
    breakpoint: bool = False
    eight_deployments: bool = False
    lock_trial: bool = False
    countershot_trial: bool = False
    deck_relay: Literal["raid", "cover", "balanced", "resume"] | None = None
    brace_trial: bool = False
    signal_line: bool = False
    gate_daily: bool | None = None


class LocalAiBattleCommandRequest(BaseModel):
    player_id: str
    kind: str
    payload: dict
    request_id: str | None = Field(default=None, min_length=1, max_length=128)


class ProfileNameRequest(BaseModel):
    model_config = {"extra": "forbid"}
    display_name: str


class ProfileBattlePoolRequest(BaseModel):
    model_config = {"extra": "forbid"}
    battle_pool_ids: list[str]


class ProfileCosmeticsRequest(BaseModel):
    model_config = {"extra": "forbid"}
    avatar_id: str | None = None
    avatar_frame_id: str | None = None
    battle_emoji_id: str | None = None
    profile_background_id: str | None = None


class MetaOperationRequest(BaseModel):
    model_config = {"extra": "forbid"}
    request_id: str


class RewardChoiceClaimRequest(BaseModel):
    model_config = {"extra": "forbid"}
    request_id: str = Field(min_length=1,max_length=160)
    option_id: str = Field(pattern=r'^(attack|defense|tactical)$')


class DailyChallengeOpeningRequest(BaseModel):
    model_config = {"extra": "forbid"}
    definition_id: str = Field(min_length=1, max_length=64)


class ShopOfferPurchaseRequest(BaseModel):
    model_config = {"extra": "forbid"}
    request_id: str = Field(min_length=1, max_length=160, strict=True)
    revision: StrictInt = Field(ge=1)
    preview_hash: str = Field(pattern=r'^[0-9a-f]{64}$', strict=True)


class SeasonMissionClaimRequest(BaseModel):
    model_config = {"extra": "forbid"}
    request_id: str = Field(min_length=1, max_length=200)
    season_id: str = Field(min_length=1, max_length=100)
    day_key: str = Field(default="", max_length=10)


class PurchaseRequest(BaseModel):
    model_config = {"extra": "forbid"}
    product_id: str
    provider: str
    transaction_id: str
    purchase_token: str = ""
    premium_policy_ack: str = ""


class AdRewardRequest(BaseModel):
    model_config = {"extra": "forbid"}
    request_id: str
    provider: str
    ad_protocol: str = ""
    ad_platform: str = ""


class TeamCreateRequest(BaseModel):
    player_id: str
    name: str
    request_id: str
    # Takım açıklaması hazır seçeneklerden biridir (safe_chat.py). Serbest
    # metin gönderen eski istemci reddedilir.
    description: str = ""
    description_id: str = ""
    min_trophies: int = 0


class TeamJoinRequest(BaseModel):
    player_id: str
    request_id: str


class TeamModuleRequest(BaseModel):
    player_id: str
    module_id: str
    request_id: str


class TeamActionRequest(BaseModel):
    player_id: str
    request_id: str


class TeamMessageRequest(BaseModel):
    player_id: str
    # Serbest yazı kapalıdır: yalnız hazır mesaj kimliği kabul edilir.
    preset_id: str = ""
    message: str = ""
    request_id: str


class TeamTrainingChallengeRequest(BaseModel):
    player_id: str
    opponent_id: str
    request_id: str


class TeamMemberActionRequest(TeamActionRequest):
    member_id: str


class TeamApplicationActionRequest(TeamActionRequest):
    applicant_id: str
    accept: bool


class TeamCosmeticsRequest(TeamActionRequest):
    emblem_id: str | None = None
    frame_id: str | None = None
    name_color_id: str | None = None


class FriendRequestOperation(BaseModel):
    player_id: str
    target_player_id: str
    request_id: str


class FriendDecisionOperation(BaseModel):
    player_id: str
    requester_id: str
    request_id: str


class SocialBattleInviteOperation(BaseModel):
    player_id: str
    opponent_id: str
    request_id: str


class EventRegistrationOperation(BaseModel):
    player_id: str
    request_id: str


class FriendRequestCancelOperation(BaseModel):
    player_id: str
    target_player_id: str
    request_id: str


class InboxNoticeSeenRequest(BaseModel):
    player_id: str
    notice_ids: list[str] = []


class InboxDismissRequest(BaseModel):
    model_config = {"extra": "forbid"}
    player_id: str
    category: str
    notice_ids: list[str] = Field(default_factory=list, max_length=200)
    all_in_category: bool = False
    restore: bool = False


class CoreSelectionRequest(BaseModel):
    model_config = {"extra": "forbid"}
    core_type_id: str


class BattlePoolPresetRequest(BaseModel):
    name: str
    battle_pool_ids: list[str]


class BattlePoolPresetRenameRequest(BaseModel):
    old_name: str
    new_name: str


class BattlePoolPresetMetaRequest(BaseModel):
    favorite: bool | None = None
    mark_used: bool = False


class MatchmakingJoinRequest(BaseModel):
    player_id: str
    team_supply: bool = False
    # İlk oyun deneyimi: istemci yönetmenli savaş ister. Hiç maç bitirmemiş
    # oyuncunun ilk Arena maçı yönetilir; eğitimi yeniden başlatan oyuncu ise
    # hesaba işlenmeyen bir eğitim maçı oynar (bkz. game/tutorial.py).
    tutorial: bool = False
    # İstemcinin tanıdığı eğitim betiği sürümü (game/tutorial.py). Alanı
    # göndermeyen eski istemci sürüm 1 sayılır ve savaşı yönetilmez.
    tutorial_script: int = 1


class AuthSessionRequest(BaseModel):
    player_id: str
    device_secret: str
    device_id: str | None = None
    device_name: str | None = None
    platform: str = "web"
    existing_only: bool = False


class ProviderSessionRequest(BaseModel):
    exchange: str
    code_verifier: str = ""
    device_secret: str
    device_id: str
    device_name: str | None = None
    platform: str = "web"


class PlayGamesStartRequest(BaseModel):
    mode: str = "link"
    code_challenge: str


class PlayGamesCompleteRequest(BaseModel):
    state: str
    code: str
    code_verifier: str

    model_config = {"extra": "forbid"}


class PlayGamesRecoveryStartRequest(BaseModel):
    expected_player_id: str = Field(min_length=3, max_length=72)
    code_challenge: str = Field(min_length=43, max_length=43)

    model_config = {"extra": "forbid"}


class ContactVerificationRequest(BaseModel):
    player_id: str
    channel: str
    destination: str


class ContactVerificationConfirmRequest(BaseModel):
    player_id: str
    channel: str
    code: str


class DeviceActionRequest(BaseModel):
    player_id: str


class RecoveryRequest(BaseModel):
    identifier: str


class RecoveryConfirmRequest(BaseModel):
    player_id: str
    code: str
    new_device_secret: str
    device_id: str | None = None


class PushSubscriptionRequest(BaseModel):
    model_config = {"extra": "forbid"}
    player_id: str
    device_id: str
    platform: str
    token: str


class InviteCodeRequest(BaseModel):
    player_id: str
    code: str | None = None
    request_id: str | None = None


class DirectMessageRequest(BaseModel):
    player_id: str
    recipient_id: str
    # Serbest yazı kapalıdır: yalnız hazır mesaj kimliği kabul edilir.
    preset_id: str = ""
    text: str = ""
    request_id: str | None = None


class DirectMessageSeenRequest(BaseModel):
    player_id: str
    request_id: str | None = None
    # Boşsa bütün sohbetler okunur (eski istemci davranışı).
    peer_id: str | None = None


class SocialSafetyRequest(BaseModel):
    player_id: str
    target_player_id: str
    request_id: str | None = None
    blocked: bool | None = None
    reason: str | None = None
    detail: str | None = None


class ParentalControlRequest(BaseModel):
    player_id: str
    pin: str = ""


class GdprDeleteRequest(BaseModel):
    player_id: str
    confirmation: str


class TelemetryEventRequest(BaseModel):
    event_id: str
    event_type: str
    timestamp_ms: int
    player_id: str | None = None
    session_id: str | None = None
    metadata: dict | None = None


class PlayerSettingsRequest(BaseModel):
    sound_volume: int | None = None
    music_volume: int | None = None
    battle_music_volume: int | None = None
    sound_muted: bool | None = None
    music_muted: bool | None = None
    vibration_enabled: bool | None = None
    graphics_quality: str | None = None
    language: str | None = None
    analytics_consent: bool | None = None
    # Yalnız analitiği ilk kez açarken gönderilir; saklanmaz (player_settings.py).
    analytics_birth_year: int | None = None


class ProductAnalyticsEventRequest(BaseModel):
    event_type: str
    dimensions: dict
    request_id: str | None = None


@app.post("/auth/session")
@persistent_operation
def create_participant_auth_session(
    request: AuthSessionRequest,
) -> dict:
    try:
        newly_created=participant_auth_service.repository.get(request.player_id) is None
        device_id = str(request.device_id or "").strip() or hashlib.sha256(
            request.device_secret.encode("utf-8")
        ).hexdigest()[:24]
        review_access_service.assert_device_allowed(request.player_id, device_id)
        if request.existing_only and participant_auth_service.repository.get(request.player_id) is None:
            raise AuthenticationError("Mevcut hesap bulunamadı; yeniden oluşturulmadı.")
        result = participant_auth_service.register_or_login(
            request.player_id,
            request.device_secret,
            device_id,
        )
        identity = participant_auth_service.verify_access_token(
            result["access_token"]
        )
        platform_service.register_device(
            request.player_id,
            device_id,
            request.device_name or f"{request.platform.title()} cihazı",
            request.platform,
            identity.token_id,
            identity.expires_at,
        )
        if RUNTIME_STRICT and player_data_repository.load(request.player_id) is None:
            # An authenticated first-time account must have durable profile
            # state before entering its first match (no client data import).
            player_profile_service.get_or_create(request.player_id)
            persist_player_data(request.player_id)
        review_access_service.record_session(request.player_id, device_id, result)
        defer_measurement(request.player_id,'cohort_started',{'category':'new_player' if newly_created else 'existing_player'})
        return {**result, "device_id": device_id}
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=401,
            detail=str(exc),
        ) from exc
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/auth/provider-session")
@persistent_operation
def create_provider_auth_session(request: ProviderSessionRequest) -> dict:
    try:
        exchange = platform_service.consume_oauth_exchange(request.exchange, code_verifier=request.code_verifier)
        review_access_service.assert_external_login_allowed(exchange["player_id"])
        if exchange.get("recovery") and (
            participant_auth_service.repository.get(exchange["player_id"]) is None
            or (RUNTIME_STRICT and player_data_repository.load(exchange["player_id"]) is None)
        ):
            raise PlatformServiceError("Kurtarılacak mevcut profil bulunamadı; yeni profil oluşturulmadı.")
        PERSISTENT_STATE.touch(exchange["player_id"])
        result = participant_auth_service.authorize_device(
            exchange["player_id"],
            request.device_secret,
            request.device_id,
        )
        identity = participant_auth_service.verify_access_token(
            result["access_token"]
        )
        platform_service.register_device(
            exchange["player_id"],
            request.device_id,
            request.device_name or f"{request.platform.title()} cihazı",
            request.platform,
            identity.token_id,
            identity.expires_at,
        )
        if RUNTIME_STRICT and player_data_repository.load(exchange["player_id"]) is None:
            player_profile_service.get_or_create(exchange["player_id"])
            persist_player_data(exchange["player_id"])
        return {
            **result,
            "device_id": request.device_id,
            "provider": exchange["provider"],
        }
    except (AuthenticationError, PlatformServiceError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/accounts/{player_id}")
def get_account_platform_view(player_id: str) -> dict:
    return platform_service.account_view(player_id)


@app.post("/auth/play-games/recovery/start")
def start_play_games_recovery(request: PlayGamesRecoveryStartRequest):
    try:
        result = platform_service.start_play_games_recovery(request.expected_player_id, request.code_challenge)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/auth/play-games/recovery/complete")
def complete_play_games_recovery(request: PlayGamesCompleteRequest):
    try:
        result = platform_service.complete_play_games_recovery(request.state, request.code, request.code_verifier)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/accounts/{player_id}/play-games/start")
def start_play_games_sign_in(player_id: str, request: PlayGamesStartRequest):
    try:
        result = platform_service.start_play_games(player_id, request.mode, request.code_challenge)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/accounts/{player_id}/play-games/complete")
def complete_play_games_sign_in(player_id: str, request: PlayGamesCompleteRequest):
    try:
        result = platform_service.complete_play_games(player_id, request.state, request.code, request.code_verifier)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# Çocuk hedef kitle kararı (docs/CHILD_AUDIENCE_AUDIT.md): oyuncunun yaşı
# sorulmadığı için yeni e-posta ya da telefon alınmaz. Uçlar eski istemci
# için durur ama her isteği kayıttan ve kod gönderiminden önce reddeder.
# Daha önce doğrulanmış iletişim bilgisiyle kurtarma (/account-recovery/…)
# çalışmaya devam eder.
CONTACT_BINDING_CLOSED_MESSAGE = (
    "E-posta ya da telefon bağlama kapalı. "
    "Hesabını Ayarlar'daki giriş yöntemlerinden biriyle koruyabilirsin."
)


@app.post("/accounts/{player_id}/verification/request")
def request_account_verification(
    player_id: str,
    request: ContactVerificationRequest,
) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    raise HTTPException(status_code=422, detail=CONTACT_BINDING_CLOSED_MESSAGE)


@app.post("/accounts/{player_id}/verification/confirm")
def confirm_account_verification(
    player_id: str,
    request: ContactVerificationConfirmRequest,
) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    # Karardan önce istenmiş bir kod da yeni bağlama oluşturamaz.
    raise HTTPException(status_code=422, detail=CONTACT_BINDING_CLOSED_MESSAGE)


# Ebeveyn denetimi (docs/CHILD_AUDIENCE_AUDIT.md): yetişkin, bu hesabın takım
# sohbetini, özel mesajını ve arkadaşlık isteklerini 4 haneli bir şifreyle
# kapatabilir. Karar sunucuda saklanır; kapalıyken ilgili işlemler yerel ve
# katı PostgreSQL yolunda kayıttan önce reddedilir.
SOCIAL_CLOSED_MESSAGE = "Sosyal özellikler ebeveyn ayarıyla kapalı."
SOCIAL_CLOSED_PEER_MESSAGE = "Bu oyuncu mesaj ve arkadaşlık isteği almıyor."


def _require_social_open(player_id: str, *peer_ids: str) -> None:
    if platform_service.social_closed(player_id):
        raise HTTPException(status_code=422, detail=SOCIAL_CLOSED_MESSAGE)
    for peer_id in peer_ids:
        if peer_id and platform_service.social_closed(peer_id):
            raise HTTPException(status_code=422, detail=SOCIAL_CLOSED_PEER_MESSAGE)


@app.post("/accounts/{player_id}/parental-controls/close-social")
def close_social_features(player_id: str, request: ParentalControlRequest) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    try:
        platform_service.close_social_features(player_id, request.pin)
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"account": platform_service.account_view(player_id)}


@app.post("/accounts/{player_id}/parental-controls/open-social")
def open_social_features(player_id: str, request: ParentalControlRequest) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    try:
        platform_service.open_social_features(player_id, request.pin)
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"account": platform_service.account_view(player_id)}


@app.get("/accounts/{player_id}/oauth/{provider}/start")
def start_account_oauth(
    player_id: str,
    provider: str,
    mode: str = Query(default="link"),
    native_target: str = Query(default="", max_length=32),
    code_challenge: str = Query(default="", max_length=128),
) -> dict:
    try:
        if mode == "login" and not code_challenge and platform_service.oauth_status().get(provider, {}).get("configured"):
            raise PlatformServiceError("Hesap girişi için cihaz doğrulama anahtarı gerekli; uygulamayı yenileyin.")
        result = platform_service.start_oauth(player_id, provider, mode=mode,
                                             native_target=native_target, code_challenge=code_challenge)
        return JSONResponse(result, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _oauth_callback_redirect(
    provider: str,
    state: str,
    code: str,
    error: str,
):
    query = {"oauth_provider": provider}
    context = platform_service.oauth_return_context(provider, state)
    if context.get("handoff"):
        query["oauth_handoff"] = context["handoff"]
    destination = f"{platform_service.web_base_url}/"
    if context.get("native_target"):
        try:
            destination = native_return_url(platform_service.web_base_url, context["native_target"])
        except ValueError:
            platform_service.cancel_oauth(provider, state)
            return RedirectResponse(f"{destination}?oauth_status=error", status_code=303,
                                    headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    def redirect():
        return RedirectResponse(f"{destination}?{urlencode(query)}", status_code=303,
                                headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    if error:
        platform_service.cancel_oauth(provider, state)
        query["oauth_status"] = "cancelled"
        return redirect()
    try:
        result = platform_service.complete_oauth(provider, state, code)
    except PlatformServiceError:
        query["oauth_status"] = "error"
        return redirect()
    query["oauth_status"] = "linked"
    if result.get("exchange"):
        query["oauth_exchange"] = result["exchange"]
    return redirect()


@app.get("/.well-known/assetlinks.json")
def android_auth_asset_links():
    try:
        return JSONResponse(asset_links(), headers={"Cache-Control": "public, max-age=300"})
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/native-auth/{target}")
def native_auth_landing(target: str):
    # Fallback if the OS has not yet verified the app link. No credentials,
    # exchange codes or external assets are embedded in this response body.
    if target not in NATIVE_AUTH_TARGETS:
        raise HTTPException(status_code=404)
    package = NATIVE_AUTH_TARGETS[target][1]
    script = ("const u=new URL(location.href);u.hash='';"
              f"document.getElementById('return').href='intent://'+u.host+u.pathname+u.search+'#Intent;scheme=https;package={package};end';")
    script_hash = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return HTMLResponse(
        '<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>GRIDSHARD — Uygulamaya dön</title><body><h1>GRIDSHARD</h1>'
        '<p>Hesap işlemini tamamlamak için oyun uygulamasına dönün. / Return to the game to finish signing in.</p>'
        '<p><a id="return">GRIDSHARD uygulamasına dön / Return to GRIDSHARD</a></p>'
        '<p>Bağlantı açılmıyorsa Android uygulama ayarlarında desteklenen bağlantıları açmaya izin verin.</p>'
        f'<script>{script}</script></body></html>',
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
                 "Content-Security-Policy": f"default-src 'none'; script-src 'sha256-{script_hash}'; base-uri 'none'; frame-ancestors 'none'"},
    )


@app.get("/oauth/{provider}/callback")
def complete_account_oauth(
    provider: str,
    state: str = Query(default=""),
    code: str = Query(default=""),
    error: str = Query(default=""),
):
    return _oauth_callback_redirect(provider, state, code, error)


@app.post("/oauth/apple/callback")
async def complete_apple_oauth(request: Request):
    try:
        body = (await request.body()).decode("utf-8")
        fields = parse_qs(body, keep_blank_values=True)
    except UnicodeDecodeError:
        fields = {}
    return _oauth_callback_redirect(
        "apple",
        str(fields.get("state", [""])[0]),
        str(fields.get("code", [""])[0]),
        str(fields.get("error", [""])[0]),
    )


@app.delete("/accounts/{player_id}/devices/{device_id}")
@persistent_operation
def revoke_account_device(
    player_id: str,
    device_id: str,
    request: DeviceActionRequest,
) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    try:
        account = platform_service.revoke_device(player_id, device_id)
        participant_auth_service.revoke_device(player_id, device_id)
        return account
    except (AuthenticationError, PlatformServiceError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/account-recovery/request")
def request_account_recovery(request: RecoveryRequest) -> dict:
    try:
        return platform_service.request_recovery(request.identifier)
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/account-recovery/confirm")
@persistent_operation
def confirm_account_recovery(request: RecoveryConfirmRequest) -> dict:
    try:
        platform_service.confirm_recovery(request.player_id, request.code)
        participant_auth_service.reset_device_secret(
            request.player_id,
            request.new_device_secret,
            request.device_id,
        )
        for device in list(platform_service.account_view(request.player_id)["devices"]):
            platform_service.revoke_device(request.player_id, device["device_id"])
        return {"player_id": request.player_id, "recovered": True}
    except (AuthenticationError, PlatformServiceError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/notifications/{player_id}")
def get_platform_notifications(player_id: str) -> dict:
    return platform_service.notification_view(player_id)


@app.post("/notifications/{player_id}/push-subscriptions")
def subscribe_platform_push(
    player_id: str,
    request: PushSubscriptionRequest,
    http_request: Request,
) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    try:
        # Abonelik yalnız o cihazın kendi oturumundan açılabilir.
        return platform_service.subscribe_push(
            player_id, request.device_id, request.platform, request.token,
            token_id=getattr(http_request.state, "authenticated_token_id", None),
        )
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.delete("/notifications/{player_id}/push-subscriptions/{device_id}")
def unsubscribe_platform_push(player_id: str, device_id: str, request: Request) -> dict:
    try:
        return platform_service.unsubscribe_push(
            player_id, device_id, token_id=getattr(request.state, "authenticated_token_id", None),
        )
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/social/{player_id}/invite-codes")
def create_social_invite_code(player_id: str, request: InviteCodeRequest) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    _require_social_open(player_id)
    return platform_service.create_invite(player_id)


@app.post("/social/{player_id}/invite-codes/accept")
@persistent_operation
def accept_social_invite_code(player_id: str, request: InviteCodeRequest) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    _require_social_open(player_id)
    if RUNTIME_STRICT:
        result = _apply_postgres_social_workflow("accept_code", player_id, request.code, request.request_id)
        return {key: value for key, value in result.items() if key not in {"affected_player_ids", "social"}} | {"social": result["social"]}
    try:
        result = platform_service.accept_invite(player_id, request.code or "")
        inviter_id = result["inviter_id"]
        with SOCIAL_LOCK:
            profile = _team_member_profile(player_id)
            inviter = _team_member_profile(inviter_id)
            if (
                inviter_id in profile.blocked_player_ids
                or player_id in inviter.blocked_player_ids
                or platform_service.is_blocked(player_id, inviter_id)
            ):
                raise PlatformServiceError("Engellenen oyuncunun daveti kullanılamaz.")
            _replace_tuple(profile, "friend_ids", (*profile.friend_ids, inviter_id))
            _replace_tuple(inviter, "friend_ids", (*inviter.friend_ids, player_id))
            persist_player_data(player_id)
            persist_player_data(inviter_id)
        platform_service.queue_notification(
            inviter_id,
            "Davet kabul edildi",
            f"{profile.display_name} artık arkadaşın.",
            f"gridshard://profile/{player_id}",
            source_player_id=player_id,
        )
        return {**result, "social": _social_view(player_id)}
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/social/{player_id}/messages")
@persistent_operation
def get_direct_messages(player_id: str, peer_id: str | None = None) -> dict:
    if platform_service.social_closed(player_id):
        return {"messages": []}
    return {"messages": platform_service.messages(player_id, peer_id)}


@app.post("/social/{player_id}/messages/seen")
@persistent_operation
def mark_direct_messages_seen(player_id: str, request: DirectMessageSeenRequest) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    peer_id = str(request.peer_id or "").strip() or None
    if RUNTIME_STRICT:
        result = _apply_postgres_social_workflow("mark_seen", player_id, peer_id, request.request_id)
        return {**result["social"], "replayed": result["replayed"]}
    platform_service.mark_conversation_seen(player_id, peer_id)
    if peer_id is None:
        with SOCIAL_LOCK:
            profile = _team_member_profile(player_id)
            profile.direct_messages_seen_at = int(time.time())
            persist_player_data(player_id)
    return _social_view(player_id)


@app.post("/social/{player_id}/messages")
@persistent_operation
def send_direct_message(player_id: str, request: DirectMessageRequest) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    _require_social_open(player_id, request.recipient_id.strip())
    if RUNTIME_STRICT:
        result = _apply_postgres_social_workflow("send_message", player_id, request.recipient_id.strip(), request.preset_id, request.request_id)
        return {"message": result["message"], "replayed": result["replayed"]}
    sender = _team_member_profile(player_id)
    recipient = _team_member_profile(request.recipient_id)
    if request.recipient_id not in sender.friend_ids:
        raise HTTPException(status_code=422, detail="Doğrudan mesaj yalnız arkadaşlara gönderilebilir.")
    if (
        request.recipient_id in sender.blocked_player_ids
        or player_id in recipient.blocked_player_ids
        or platform_service.is_blocked(player_id, request.recipient_id)
    ):
        raise HTTPException(status_code=422, detail="Engellenen oyuncuya mesaj gönderilemez.")
    try:
        message = platform_service.send_message(
            player_id, request.recipient_id, request.preset_id
        )
        platform_service.queue_notification(
            request.recipient_id,
            "Yeni mesaj",
            f"{sender.display_name} sana mesaj gönderdi.",
            f"gridshard://friends/messages/{player_id}",
            source_player_id=player_id,
        )
        return {"message": message}
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/social/{player_id}/block")
@persistent_operation
def set_social_block(player_id: str, request: SocialSafetyRequest) -> dict:
    if request.player_id != player_id or request.target_player_id == player_id:
        raise HTTPException(status_code=403, detail="Geçersiz engelleme işlemi.")
    blocked = request.blocked is not False
    if RUNTIME_STRICT:
        result = _apply_postgres_friend_operation(
            "block" if blocked else "unblock", player_id,
            request.target_player_id.strip(), request.request_id,
        )
        return {
            "blocked_player_ids": list(_team_member_profile(player_id).blocked_player_ids),
            "social": result["social"], "replayed": result["replayed"],
        }
    with SOCIAL_LOCK:
        profile = _team_member_profile(player_id)
        target = _team_member_profile(request.target_player_id)
        if blocked:
            _replace_tuple(profile, "blocked_player_ids", (*profile.blocked_player_ids, request.target_player_id))
        else:
            _replace_tuple(profile, "blocked_player_ids", (value for value in profile.blocked_player_ids if value != request.target_player_id))
        for owner, other_id in ((profile, request.target_player_id), (target, player_id)):
            _replace_tuple(owner, "friend_ids", (value for value in owner.friend_ids if value != other_id))
            _replace_tuple(owner, "incoming_friend_request_ids", (value for value in owner.incoming_friend_request_ids if value != other_id))
            _replace_tuple(owner, "outgoing_friend_request_ids", (value for value in owner.outgoing_friend_request_ids if value != other_id))
        persist_player_data(player_id)
        persist_player_data(request.target_player_id)
    return {
        "blocked_player_ids": platform_service.set_block(
            player_id, request.target_player_id, blocked
        ),
        "social": _social_view(player_id),
    }


@app.post("/social/{player_id}/reports")
def report_social_player(player_id: str, request: SocialSafetyRequest) -> dict:
    if request.player_id != player_id or request.target_player_id == player_id:
        raise HTTPException(status_code=403, detail="Geçersiz şikâyet işlemi.")
    try:
        return platform_service.report(
            player_id,
            request.target_player_id,
            request.reason or "other",
            request.detail or "",
        )
    except PlatformServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/social/{player_id}/share/{target_player_id}")
def share_player_profile(player_id: str, target_player_id: str) -> dict:
    del player_id
    base = platform_service.web_base_url
    return {
        "deep_link": f"gridshard://profile/{target_player_id}",
        "web_link": f"{base}/profile/{target_player_id}",
    }


@app.get("/accounts/{player_id}/data-export")
@persistent_operation
def export_account_data(player_id: str) -> JSONResponse:
    # Export is a read, not a save: do not overwrite a cold account with a
    # default profile, and do not hand a client any restore capability.
    _team_member_profile(player_id)
    snapshot = player_data_store_service.build_snapshot(player_id).to_dict()
    try:
        analytics_events = product_analytics_service.events_for(player_id)
    except ProductAnalyticsStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    payload = build_personal_export(
        snapshot, platform_service.export_data(player_id),
        participant_auth_service.signing_key,
        product_analytics=analytics_events,
    )
    return JSONResponse(payload, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})


@app.post("/accounts/{player_id}/delete")
@persistent_operation
def delete_account_data(player_id: str, request: GdprDeleteRequest) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    if request.confirmation.strip() != f"SIL {player_id}":
        raise HTTPException(status_code=422, detail=f"Onay metni `SIL {player_id}` olmalıdır.")
    if RUNTIME_STRICT:
        with SOCIAL_LOCK:
            result = PostgresAccountErasure(
                postgres_pool, platform_service, team_service, player_data_repository,
                participant_auth_service.repository, product_analytics_service,
            ).erase(player_id)
            for owner_id in result.pop("affected_player_ids"):
                player_data_store_service.load_player(owner_id)
            player_profile_service._profiles.pop(player_id, None)
            player_statistics_service._statistics.pop(player_id, None)
            player_settings_service._settings.pop(player_id, None)
            return {"player_id": player_id, **result, "gdpr_erasure_completed": True}
    profile = _team_member_profile(player_id)
    if profile.team_id:
        try:
            team_service.leave_team(
                profile.team_id, player_id, f"gdpr-delete:{player_id}"
            )
        except TeamServiceError:
            pass
    for other in list(player_profile_service._profiles.values()):
        if other.player_id == player_id:
            continue
        changed = False
        for attribute in (
            "friend_ids", "incoming_friend_request_ids",
            "outgoing_friend_request_ids", "blocked_player_ids",
        ):
            values = tuple(value for value in getattr(other, attribute) if value != player_id)
            if values != getattr(other, attribute):
                setattr(other, attribute, values)
                changed = True
        if changed:
            persist_player_data(other.player_id)
    player_settings_service.update(player_id, analytics_consent=False)
    persist_player_data(player_id)
    try:
        product_analytics_service.erase_player(player_id)
    except ProductAnalyticsStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    with PERSISTENT_STATE.lock:
        gate_daily.erase_player(team_service, player_id)
        deleted = player_data_repository.delete(player_id)
    platform_service.erase(player_id)
    identity_deleted = participant_auth_service.delete_identity(player_id)
    player_profile_service._profiles.pop(player_id, None)
    player_statistics_service._statistics.pop(player_id, None)
    player_settings_service._settings.pop(player_id, None)
    return {
        "player_id": player_id,
        "deleted": bool(deleted or identity_deleted),
        "identity_deleted": identity_deleted,
        "gdpr_erasure_completed": True,
    }


TELEMETRY_METADATA_MAX_BYTES = 4096


@app.post("/telemetry/events")
def record_telemetry_event(
    request: TelemetryEventRequest,
    http_request: Request,
) -> dict:
    metadata = dict(request.metadata or {})
    try:
        metadata_size = len(json.dumps(metadata, ensure_ascii=False).encode("utf-8"))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Telemetri metadata geçersiz.") from exc
    if metadata_size > TELEMETRY_METADATA_MAX_BYTES:
        raise HTTPException(status_code=413, detail="Telemetri metadata çok büyük.")
    # Kimlik doğrulaması açıkken olay belirtecin sahibine yazılır.
    authenticated_player_id = getattr(http_request.state, "authenticated_player_id", None)
    try:
        accepted = telemetry_service.record(
            TelemetryEvent(
                event_id=request.event_id,
                event_type=request.event_type,
                timestamp_ms=request.timestamp_ms,
                player_id=authenticated_player_id or request.player_id,
                session_id=request.session_id,
                metadata=metadata,
            )
        )
    except TelemetryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "accepted": accepted,
        "duplicate": not accepted,
    }


@app.get("/telemetry/events")
def get_telemetry_events(
    http_request: Request,
    player_id: str | None = None,
    session_id: str | None = None,
    event_type: str | None = None,
) -> dict:
    # Kimlik doğrulaması açıkken yalnız belirtecin sahibinin olayları döner;
    # süzgeçsiz istek bütün oyuncuların kaydını vermez.
    authenticated_player_id = getattr(http_request.state, "authenticated_player_id", None)
    if authenticated_player_id:
        player_id = authenticated_player_id
    return {
        "events": telemetry_service.events(
            player_id=player_id,
            session_id=session_id,
            event_type=event_type,
        )
    }


@app.post("/player-data/{player_id}/save")
def save_player_data(
    player_id: str,
) -> dict:
    raise HTTPException(status_code=410, detail="İlerleme yalnız sunucudaki oyun işlemleriyle kaydedilir.")


@app.post("/player-data/{player_id}/load")
def load_player_data(
    player_id: str,
) -> dict:
    raise HTTPException(status_code=410, detail="Dışa aktarılan veya istemcide düzenlenen ilerleme yüklenemez.")


@app.delete("/player-data/{player_id}")
def delete_player_data(
    player_id: str,
) -> dict:
    raise HTTPException(status_code=410, detail="Hesap silmek için Ayarlar'daki onaylı hesap silme işlemini kullanın.")


def _redis_matchmaking_enabled() -> bool:
    return runtime_coordinator.redis is not None


def _tutorial_training_deck(match_id) -> list[str] | None:
    """Eğitim maçında oyuncunun kurulumda göndereceği deste; diğer maçlarda None."""
    try:
        session = pvp_service.get_session(str(match_id or ""))
    except PvPSessionError:
        return None
    if (
        session.tutorial is None
        or session.engine.state.match_type != TUTORIAL_TRAINING_MATCH_TYPE
    ):
        return None
    return list(TUTORIAL_PLAYER_DECK)


def _with_tutorial_training_deck(response: dict) -> dict:
    # Alan yalnız eğitim maçında bulunur; istemci desteyi buna göre değiştirir.
    if response.get("matched"):
        deck = _tutorial_training_deck(response.get("session_id"))
        if deck:
            response["tutorial_deck"] = deck
    return response


def _matchmaking_pair_response(pair: MatchmakingPair) -> dict:
    return _with_tutorial_training_deck({
        "matched": True,
        "session_id": pair.match_id,
        "players": [pair.player_a_id, pair.player_b_id],
        "rating_difference": pair.rating_difference,
        "opponent_type": pair.opponent_type,
        "match_owner": pair.owner_instance_id or None,
        "websocket_base_url": pair.websocket_base_url or None,
    })


async def _matchmaking_pair_for(player_id: str) -> MatchmakingPair | None:
    if _redis_matchmaking_enabled():
        return await redis_matchmaking_service.matched_pair_for(player_id)
    return matchmaking_service.matched_pair_for(player_id)


async def _matchmaking_enqueue(
    player_id: str,
    *,
    rating: int,
    league_name_tr: str,
    level: int,
) -> MatchmakingEntry | MatchmakingPair:
    if _redis_matchmaking_enabled():
        return await redis_matchmaking_service.enqueue(
            player_id,
            rating=rating,
            league_name_tr=league_name_tr,
            level=level,
        )
    return matchmaking_service.enqueue(
        player_id,
        rating=rating,
        league_name_tr=league_name_tr,
        level=level,
    )


async def _matchmaking_try_match(player_id: str) -> MatchmakingPair | None:
    if _redis_matchmaking_enabled():
        return await redis_matchmaking_service.try_match(player_id)
    return matchmaking_service.try_match(player_id)


async def _matchmaking_snapshot(player_id: str) -> dict:
    if _redis_matchmaking_enabled():
        snapshot = await redis_matchmaking_service.queue_snapshot(player_id)
    else:
        snapshot = matchmaking_service.queue_snapshot(player_id)
    snapshot["ai_only"] = MATCHMAKING_AI_ONLY
    snapshot["ai_fallback_after_seconds"] = MATCHMAKING_AI_FALLBACK_SECONDS
    return snapshot


async def _matchmaking_match_with_ai(player_id: str, *, team_supply: bool = False) -> MatchmakingPair:
    if _redis_matchmaking_enabled():
        return await redis_matchmaking_service.match_with_ai(player_id, team_supply=team_supply)
    return matchmaking_service.match_with_ai(player_id, team_supply=team_supply)


async def _matchmaking_cancel_player(player_id: str) -> bool:
    if _redis_matchmaking_enabled():
        return await redis_matchmaking_service.cancel(player_id)
    return matchmaking_service.cancel(player_id)


async def _matchmaking_clear_match(player_id: str) -> bool:
    if _redis_matchmaking_enabled():
        return await redis_matchmaking_service.clear_match(player_id)
    pair=matchmaking_service.matched_pair_for(player_id)
    matchmaking_service.clear_match(player_id)
    return pair is not None


def _matchmaking_pair_is_stale(pair: MatchmakingPair) -> bool:
    try:
        session=pvp_service.get_session(pair.match_id)
    except PvPSessionError:
        if not pair.ready:
            return False
        if not _redis_matchmaking_enabled():
            return True
        return (
            pair.owner_instance_id
            == redis_matchmaking_service.instance_id
        )
    return session.engine.state.status.value == "finished"


def _ensure_human_match_session(pair: MatchmakingPair) -> None:
    try:
        pvp_service.get_session(pair.match_id)
        return
    except PvPSessionError:
        pass

    session = pvp_service.create_session(
        pair.match_id,
        setup_required=True,
        auto_start_when_ready=True,
        normalized=False,
    )
    pvp_service.join(
        session.session_id,
        pair.player_a_id,
        display_name=player_profile_service.get_or_create(pair.player_a_id).display_name,
    )
    pvp_service.join(
        session.session_id,
        pair.player_b_id,
        display_name=player_profile_service.get_or_create(pair.player_b_id).display_name,
    )
    attach_player_progression_to_session(session.session_id, pair.player_a_id)
    attach_player_progression_to_session(session.session_id, pair.player_b_id)


@persistent_operation
def _matchmaking_player_details(player_id):
    profile = player_profile_service.get_or_create(player_id)
    return {"rating":profile.rating, "league_name_tr":profile.league_name_tr,
            "level":profile.level, "match_level":round((sum(1 + profile.module_upgrade_levels.get(mid, 0)
                for mid in profile.preferred_battle_pool_ids) / 6 + 1 + profile.core_upgrade_levels.get(profile.selected_core_type, 0)) / 2)}


def _provision_match_state(pair, background_tasks, tutorial=False):
    accounts = [pair.player_a_id] if pair.opponent_type == "ai" else [pair.player_a_id, pair.player_b_id]
    with PERSISTENT_STATE.lock:
        existed = pair.match_id in pvp_service._sessions
        try:
            with _pending_results_barrier(), _persistent_operation(accounts):
                if RUNTIME_STRICT and any(player_data_repository.load(owner) is None for owner in accounts):
                    raise HTTPException(status_code=404, detail="Eşleşme katılımcısı artık mevcut değil.")
                if pair.opponent_type == "ai":
                    _create_matchmaking_ai_session(
                        pair,
                        background_tasks=background_tasks,
                        tutorial=tutorial,
                    )
                else:
                    _ensure_human_match_session(pair)
        except BaseException:
            # A new, half-provisioned RAM session must never be published as
            # ready on the next retry. Existing live sessions are not removed.
            if not existed:
                pvp_service.delete_session(pair.match_id)
            raise


async def _provision_match_session(
    pair: MatchmakingPair,
    background_tasks: BackgroundTasks | None = None,
    *,
    tutorial: bool = False,
) -> MatchmakingPair:
    distributed = _redis_matchmaking_enabled()
    if distributed and pair.ready:
        return pair
    if (
        distributed
        and pair.owner_instance_id != redis_matchmaking_service.instance_id
    ):
        return pair

    await asyncio.to_thread(_provision_match_state, pair, background_tasks, tutorial)

    if distributed:
        pair = await redis_matchmaking_service.mark_ready(pair)
        await runtime_coordinator.touch_session(
            pair.match_id,
            ttl_seconds=360,
            player_ids=(pair.player_a_id, pair.player_b_id),
            websocket_base_url=MATCHMAKING_PUBLIC_WS_BASE_URL,
        )
    return pair


def _record_human_matchmaking_telemetry(pair: MatchmakingPair) -> None:
    for matched_player_id in (pair.player_a_id, pair.player_b_id):
        telemetry_service.record_now(
            event_id=(
                f"server:{pair.match_id}:"
                f"matchmaking_matched:{matched_player_id}"
            ),
            event_type="matchmaking_matched",
            player_id=matched_player_id,
            session_id=pair.match_id,
            metadata={
                "rating_difference": pair.rating_difference,
                "match_owner": pair.owner_instance_id or None,
            },
        )


def _raise_matchmaking_backend_error(exc: Exception) -> None:
    runtime_coordinator.last_error = str(exc)
    raise HTTPException(
        status_code=503,
        detail="Dağıtık eşleştirme hizmetine şu anda ulaşılamıyor.",
    ) from exc


@persistent_operation
def _require_team_supply_arena(player_id: str) -> None:
    if not player_features_eligible(player_id):
        raise HTTPException(status_code=403, detail='Takım İkmali bu hesap için kullanılamıyor.')
    profile = _team_member_profile(player_id)
    goal = team_shared_goal.view(team_service, profile, player_profile_service.now())['current']
    if not goal or goal['locked_to_previous_team']:
        raise HTTPException(status_code=409, detail='Takım İkmali için açık bir takım hedefi gerekli.')
    if goal.get('weekend') and (goal['completed'] or goal['personal'] >= goal['personal_cap']):
        raise HTTPException(status_code=409, detail='Bu hafta sonu için katkı sınırına ulaşıldı.')


@app.post("/matchmaking/join")
async def matchmaking_join(
    request: MatchmakingJoinRequest,
    background_tasks: BackgroundTasks,
) -> dict:
    try:
        existing_match = await _matchmaking_pair_for(request.player_id)
        if (
            existing_match is not None
            and _matchmaking_pair_is_stale(existing_match)
        ):
            await _matchmaking_clear_match(request.player_id)
            existing_match=None
        if existing_match is not None:
            existing_match = await _provision_match_session(
                existing_match,
                background_tasks,
            )
            if existing_match.ready:
                return _matchmaking_pair_response(existing_match)
            return {
                "matched": False,
                "queue": await _matchmaking_snapshot(request.player_id),
            }

        if request.team_supply:
            await asyncio.to_thread(_require_team_supply_arena, request.player_id)
            match = await _matchmaking_match_with_ai(request.player_id, team_supply=True)
            match = await _provision_match_session(match, background_tasks)
            if match.ready:
                return _matchmaking_pair_response(match)
            return {"matched": False, "queue": await _matchmaking_snapshot(request.player_id)}

        profile = await asyncio.to_thread(_matchmaking_player_details, request.player_id)
        # Yönetmenli savaş her zaman AI rakiple oynanır. İlk maç mı, eğitim
        # maçı mı olduğuna oturum kurulurken karar verilir.
        # 0: eğitim istenmedi; aksi halde istemcinin betik sürümü (en az 1).
        tutorial_match = max(1, int(request.tutorial_script)) if request.tutorial else 0
        queue_entry = await _matchmaking_enqueue(
            request.player_id,
            rating=profile["rating"],
            league_name_tr=profile["league_name_tr"],
            level=profile["match_level"],
        )
        _queue_product_measurement(request.player_id,'journey_transition',{
            'step':'match_requested','flow':'training' if tutorial_match else 'arena','opponent':'none',
        },'first-accepted-match-request')
        if isinstance(queue_entry, MatchmakingPair):
            queue_entry = await _provision_match_session(
                queue_entry,
                background_tasks,
            )
            if queue_entry.ready:
                return _matchmaking_pair_response(queue_entry)
            return {
                "matched": False,
                "queue": await _matchmaking_snapshot(request.player_id),
            }

        # The JSON telemetry repository can be large during long beta runs.
        # Recording it after the response keeps matchmaking off the disk-I/O
        # critical path while preserving the same event.
        background_tasks.add_task(
            telemetry_service.record_now,
            event_id=(
                f"server:matchmaking:{request.player_id}:"
                f"{round(queue_entry.joined_at * 1000)}"
            ),
            event_type="matchmaking_started",
            player_id=request.player_id,
            metadata={
                "rating": profile["rating"],
                "league_name_tr": profile["league_name_tr"],
                "level": profile["level"],
            },
        )

        # Normal PvP prefers a human; only tutorials/explicit AI-only mode
        # skip the search window. Status polling tries humans before AI too.
        match = (
            await _matchmaking_match_with_ai(request.player_id)
            if MATCHMAKING_AI_ONLY or tutorial_match
            else await _matchmaking_try_match(request.player_id)
        )
        if match is None:
            return {
                "matched": False,
                "queue": await _matchmaking_snapshot(request.player_id),
            }

        match = await _provision_match_session(
            match,
            background_tasks,
            tutorial=tutorial_match,
        )
        if not match.ready:
            return {
                "matched": False,
                "queue": await _matchmaking_snapshot(request.player_id),
            }
        if match.opponent_type == "human":
            _record_human_matchmaking_telemetry(match)
        return _matchmaking_pair_response(match)
    except (MatchmakingError, PvPSessionError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        if _redis_matchmaking_enabled():
            _raise_matchmaking_backend_error(exc)
        raise


@app.delete("/matchmaking/{player_id}")
async def matchmaking_cancel(player_id: str) -> dict:
    try:
        cancelled = await _matchmaking_cancel_player(player_id)
        pair = await _matchmaking_pair_for(player_id)
        if pair is not None:
            try:
                session = pvp_service.get_session(pair.match_id)
            except PvPSessionError:
                session = None
            if session is not None and session.engine.state.status == BattleStatus.WAITING:
                # A found opponent is still cancellable until the battle starts.
                await _matchmaking_clear_match(player_id)
                pvp_service.delete_session(pair.match_id)
                cancelled = True
    except Exception as exc:
        if _redis_matchmaking_enabled():
            _raise_matchmaking_backend_error(exc)
        raise
    return {"player_id": player_id, "cancelled": cancelled}


@app.get("/matchmaking/{player_id}")
async def matchmaking_status(
    player_id: str,
    background_tasks: BackgroundTasks,
) -> dict:
    try:
        snapshot = await _matchmaking_snapshot(player_id)
        if snapshot.get("queued") and not snapshot.get("provisioning") and not MATCHMAKING_AI_ONLY:
            pair = await _matchmaking_try_match(player_id)
            if pair is not None:
                await _provision_match_session(pair, background_tasks)
                snapshot = await _matchmaking_snapshot(player_id)
        if snapshot.get("provisioning"):
            pair = await _matchmaking_pair_for(player_id)
            if pair is not None:
                await _provision_match_session(pair, background_tasks)
                snapshot = await _matchmaking_snapshot(player_id)
        if (
            snapshot.get("queued")
            and not snapshot.get("provisioning")
            and (
                MATCHMAKING_AI_ONLY
                or int(snapshot.get("waited_seconds", 0))
                >= MATCHMAKING_AI_FALLBACK_SECONDS
            )
        ):
            pair = await _matchmaking_match_with_ai(player_id)
            pair = await _provision_match_session(pair, background_tasks)
            snapshot = await _matchmaking_snapshot(player_id)
        return _with_tutorial_training_deck(snapshot)
    except (MatchmakingError, PvPSessionError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        if _redis_matchmaking_enabled():
            _raise_matchmaking_backend_error(exc)
        raise


@app.get("/settings/{player_id}")
@persistent_operation
def get_player_settings(
    player_id: str,
) -> dict:
    return (
        player_settings_service
        .get_or_create(player_id)
        .to_view()
    )


def _analytics_actor(request: Request) -> str:
    try:
        token = participant_auth_service.bearer_token(request.headers.get("authorization"))
        identity = participant_auth_service.verify_access_token(token)
        if platform_service.token_is_revoked(identity.player_id, identity.token_id):
            raise AuthenticationError("Bu cihaz oturumu sonlandırılmış.")
        review_access_service.assert_identity_allowed(identity)
        return identity.player_id
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.get("/analytics/schema")
def product_analytics_schema() -> dict:
    return {
        "schema_version": 1,
        "default_consent": False,
        "retention_days": RETENTION_DAYS,
        "events": {name: {key: sorted(values) for key, values in fields.items()} for name, fields in EVENT_DIMENSIONS.items()},
    }


@app.post("/analytics/events")
def record_product_analytics(request: Request, event: ProductAnalyticsEventRequest) -> dict:
    player_id = _analytics_actor(request)
    try:
        product_analytics_service._validate(event.event_type,event.dimensions,client=True)
        if event.event_type=='session_started':
            product_analytics_service.begin_cohort(player_id,'existing_player')
        accepted = product_analytics_service.record(
            player_id, event.event_type, event.dimensions, request_id=event.request_id,
        )
    except ProductAnalyticsStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ProductAnalyticsError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"accepted": accepted}


@app.get("/analytics/my-events")
def my_product_analytics(request: Request) -> JSONResponse:
    player_id = _analytics_actor(request)
    try:
        events = product_analytics_service.events_for(player_id)
    except ProductAnalyticsStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return JSONResponse({"events": events}, headers={"Cache-Control": "no-store"})


@app.delete("/analytics/my-events")
def delete_my_product_analytics(request: Request) -> dict:
    player_id = _analytics_actor(request)
    try:
        removed = product_analytics_service.erase_player(player_id)
    except ProductAnalyticsStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"deleted_events": removed}


@app.put("/settings/{player_id}")
@persistent_operation
def update_player_settings(
    player_id: str,
    request: PlayerSettingsRequest,
) -> dict:
    previously_enabled=analytics_enabled(player_settings_service.get_or_create(player_id).to_view())
    try:
        settings = player_settings_service.update(
            player_id,
            sound_volume=request.sound_volume,
            music_volume=request.music_volume,
            battle_music_volume=request.battle_music_volume,
            sound_muted=request.sound_muted,
            music_muted=request.music_muted,
            vibration_enabled=(
                request.vibration_enabled
            ),
            graphics_quality=(
                request.graphics_quality
            ),
            language=request.language,
            analytics_consent=request.analytics_consent,
            analytics_birth_year=request.analytics_birth_year,
        )
    except PlayerSettingsError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    persist_player_data(
        player_id
    )
    # Kapatma isteği ve açılamayan izin (yaş yanıtı) aynı sonucu verir: kayıt kalmaz.
    if request.analytics_consent is not None and not settings.analytics_consent:
        try:
            product_analytics_service.erase_player(player_id)
        except ProductAnalyticsStorageError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not previously_enabled and analytics_enabled(settings.to_view()):
        defer_measurement(player_id,'cohort_started',{'category':'late_opt_in'})
    return settings.to_view()


@app.get("/progression/battles/{battle_id}/{player_id}")
@persistent_operation
def get_battle_progression(
    battle_id: str,
    player_id: str,
) -> dict:
    result = PostgresBattleResults(postgres_pool).player_result(battle_id, player_id) if RUNTIME_STRICT else (
        player_progression_service
        .player_result(
            battle_id,
            player_id,
        )
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Maç ilerleme sonucu bulunamadı.",
        )

    return result


@app.get("/post-match/{battle_id}/{player_id}")
def get_post_match_sync(
    battle_id: str,
    player_id: str,
) -> dict:
    progression = PostgresBattleResults(postgres_pool).player_result(battle_id, player_id) if RUNTIME_STRICT else (
        player_progression_service
        .player_result(
            battle_id,
            player_id,
        )
    )
    if progression is None:
        # The terminal WebSocket result is authoritative. If persistence or
        # telemetry failed in the runner callback, rebuild the idempotent
        # post-match projections from the still-live finished session.
        try:
            session = pvp_service.get_session(battle_id)
            if session.engine.state.status.value == "finished":
                process_completed_pvp_battle(
                    session.engine.state
                )
        except Exception:
            pass
        progression = PostgresBattleResults(postgres_pool).player_result(battle_id, player_id) if RUNTIME_STRICT else (
            player_progression_service
            .player_result(
                battle_id,
                player_id,
            )
        )
    if progression is None:
        raise HTTPException(
            status_code=404,
            detail="Maç sonu ilerleme sonucu bulunamadı.",
        )

    with _persistent_operation([player_id]):
        return _post_match_view(battle_id, player_id, progression)


def _post_match_view(battle_id, player_id, progression):
    return {
        "battle_id": battle_id,
        "player_id": player_id,
        "match_type": progression["match_type"],
        "match_label_tr": progression["match_label_tr"],
        "ranked_eligible": progression["ranked_eligible"],
        "progression": progression,
        "profile": (
            player_profile_service
            .get_or_create(
                player_id
            )
            .to_view()
        ),
        "statistics": (
            player_statistics_service
            .get_or_create(
                player_id
            )
            .to_view()
        ),
    }


@app.get("/statistics/{player_id}")
@persistent_operation
def get_statistics(
    player_id: str,
) -> dict:
    return (
        player_statistics_service
        .get_or_create(player_id)
        .to_view()
    )


@app.get("/profile/{player_id}/battle-history")
@persistent_operation
def get_player_battle_history(player_id: str, limit: int = 30) -> dict:
    return {"battles": PostgresBattleResults(postgres_pool).history(player_id, limit) if RUNTIME_STRICT else []}


def _leaderboard_profile_rows() -> list[dict]:
    """Merge persisted players with authoritative profiles already in memory."""
    players: dict[str, dict] = {}
    current_season = season_descriptor()

    for snapshot in player_data_repository.list_snapshots():
        profile = dict(snapshot.profile)
        meta = dict(profile.get("meta_progression_state") or {})
        # Güncellemeden beri oturum açmamış oyuncunun kaydı eski ölçekte durur.
        rating = rating_on_current_scale(
            int(profile.get("rating", 0)), meta.get("trophy_scale_version", 1)
        )
        if meta.get("active_season_id") != current_season["id"] and rating >= LEAGUE_FLOOR_RATING:
            rating = LEAGUE_FLOOR_RATING
        players[snapshot.player_id] = {
            "player_id": snapshot.player_id,
            "display_name": str(profile.get("display_name") or snapshot.player_id),
            "rating": rating,
            "core_damage": max(
                0,
                int(dict(meta.get("lifetime_stats") or {}).get("core_damage_dealt", 0)),
            ),
            "team_id": profile.get("team_id"),
            "team_name": profile.get("team_name"),
            "is_bot": False,
            "weekly_matches": max(0, int(meta.get("weekly_tournament_matches", 0))),
            "weekly_wins": max(0, int(meta.get("weekly_tournament_wins", 0))),
            "weekly_period": str(meta.get("weekly_tournament_period", "")),
            "weekly_registered_period": str(meta.get("weekly_tournament_registered_period", "")),
            "weekly_trophies_earned": max(0, int(meta.get("weekly_tournament_trophies_earned", 0))),
            "team_tournament_matches": max(0, int(meta.get("team_tournament_matches", 0))),
            "team_tournament_wins": max(0, int(meta.get("team_tournament_wins", 0))),
            "team_tournament_points": max(
                0,
                int(
                    meta.get(
                        "team_tournament_contribution_points",
                        meta.get("team_tournament_wins", 0),
                    )
                ),
            ),
            "team_tournament_period": str(meta.get("team_tournament_period", "")),
            "team_registered_period": str(meta.get("team_tournament_registered_period", "")),
        }

    for player_id in list(player_profile_service._profiles):
        profile = player_profile_service.get_or_create(player_id)
        players[player_id] = {
            "player_id": player_id,
            "display_name": profile.display_name,
            "rating": max(0, int(profile.rating)),
            "core_damage": max(0, int(profile.lifetime_stats.get("core_damage_dealt", 0))),
            "team_id": profile.team_id,
            "team_name": profile.team_name,
            "is_bot": False,
            "weekly_matches": profile.weekly_tournament_matches,
            "weekly_wins": profile.weekly_tournament_wins,
            "weekly_period": profile.weekly_tournament_period,
            "weekly_registered_period": profile.weekly_tournament_registered_period,
            "weekly_trophies_earned": profile.weekly_tournament_trophies_earned,
            "team_tournament_matches": profile.team_tournament_matches,
            "team_tournament_wins": profile.team_tournament_wins,
            "team_tournament_points": profile.team_tournament_contribution_points,
            "team_tournament_period": profile.team_tournament_period,
            "team_registered_period": profile.team_tournament_registered_period,
        }
    for bot in BOTS:
        players[str(bot["id"])] = {
            "player_id": str(bot["id"]),
            "display_name": str(bot["display_name"]),
            "rating": max(0, int(bot.get("rating", 0))),
            "core_damage": max(0, int(bot.get("core_damage", 0))),
            "team_id": bot.get("team_id"),
            "team_name": bot.get("team_name"),
            "is_bot": True,
            "weekly_matches": 0,
            "weekly_wins": 0,
            "weekly_period": "",
            "weekly_registered_period": "",
            "weekly_trophies_earned": 0,
            "team_tournament_matches": 0,
            "team_tournament_wins": 0,
            "team_tournament_points": 0,
            "team_tournament_period": "",
            "team_registered_period": "",
        }
    return list(players.values())



# --- Takımlar arası turnuva ------------------------------------------------
# Kurallar ve eşleşme team_tournament.py içindedir; takvim sezonla aynı dört
# haftalık döngüdür. Kayıtlar ve oynanan maç ayakları takım deposunda dönem
# kimliğiyle tutulur; AI takımları her dönem katılır.

def _team_roster_snapshot(team: dict) -> list[dict]:
    roster = []
    for member_id in team.get("member_ids", []):
        if not player_features_eligible(member_id):
            continue
        profile = _team_member_profile(str(member_id))
        roster.append({
            "player_id": str(member_id),
            "display_name": profile.display_name,
            "rating": max(0, int(profile.rating)),
        })
    return roster


def _team_tournament_state(period_id: str) -> dict:
    """Dönemin kayıtları ve oynanan maç ayakları."""
    return team_service.tournament_state(period_id)


def _events_view(moment: datetime | None = None) -> dict:
    current = moment or datetime.now(timezone.utc)
    view = build_events_view(
        _leaderboard_profile_rows(),
        current,
        team_tournament_state=_team_tournament_state(team_tournament_period_id(current)),
    )
    view['deferred_reward_plan'] = team_service.competition_reward_state()['deferred']
    return view


def _first_season_ai_teams(period_id: str) -> dict:
    return first_season_ai_teams(_leaderboard_profile_rows(), period_id)


def _team_tournament_final_standings(period_id: str) -> list[dict]:
    closed = team_service.competition_reward_state()['closures'].get(f'team_tournament:{period_id}')
    if closed is not None:
        return closed['standings']
    calendar = team_tournament_calendar(period_id)
    state = _team_tournament_state(period_id)
    return build_team_tournament_view(
        period_id,
        calendar["ends_at"],
        registrations=state["registrations"],
        ai_teams=_first_season_ai_teams(period_id),
        legs=state["legs"],
    )["standings"]


def _team_tournament_periods_to_settle(profile, moment: datetime) -> list[str]:
    """Turnuvası bitmiş (4. hafta Pazar'ı geçmiş) ve oyuncunun maç oynadığı dönemler."""
    candidates = {str(profile.team_tournament_period or ""), team_tournament_period_id(moment)}
    ready = []
    for period_id in candidates:
        try:
            calendar = team_tournament_calendar(period_id)
        except (TypeError, ValueError):
            continue
        if moment >= calendar["ends_at"]:
            ready.append(period_id)
    return sorted(ready)


def _record_team_tournament_leg(state) -> None:
    """Takım turnuvası maçının sonucunu kendi maç ayağına bir kez yazar."""
    session_id = str(getattr(state, "battle_id", "") or "")
    if not session_id.startswith(TEAM_TOURNAMENT_SESSION_PREFIX):
        return
    leg_id = session_id[len(TEAM_TOURNAMENT_SESSION_PREFIX):]
    period_id = team_tournament_period_of_leg(leg_id)
    try:
        located = locate_team_tournament_leg(
            period_id,
            leg_id,
            registrations=_team_tournament_state(period_id)["registrations"],
            ai_teams=_first_season_ai_teams(period_id),
        )
    except (TypeError, ValueError):
        return
    if located is None:
        return
    pairing = located["pairing"]
    participants = {pairing["home_player_id"], pairing["away_player_id"]}
    winner = str(getattr(state, "winner_player_id", "") or "")
    loser = str(getattr(state, "loser_player_id", "") or "")
    draw = bool(getattr(state, "is_draw", False)) or winner not in participants
    team_service.record_tournament_leg(period_id, leg_id, {
        "winner_player_id": None if draw else winner,
        "loser_player_id": None if draw else loser,
        "draw": draw,
        "battle_id": session_id,
        "finish_reason": str(getattr(state, "finish_reason", "") or ""),
    })


def _ranked_player_rows(players: list[dict], value_key: str) -> list[dict]:
    players = [row for row in players if ranking_eligible(row["player_id"], is_bot=row.get("is_bot"), moment=datetime.now(timezone.utc))]
    ordered = sorted(
        players,
        key=lambda row: (
            -int(row[value_key]),
            row["player_id"],
        ),
    )[:100]
    return [
        {
            "position": index,
            "player_id": row["player_id"],
            "display_name": row["display_name"],
            "rank_name_tr": rank_stage_for_rating(row["rating"])["name_tr"],
            "rank_stage_id": rank_stage_for_rating(row["rating"])["id"],
            "value": int(row[value_key]),
            "is_bot": bool(row.get("is_bot")),
        }
        for index, row in enumerate(ordered, start=1)
    ]


def _synthetic_bot_record(bot: dict) -> dict:
    """Build a plausible, bounded lifetime record for a canonical AI player."""
    rating = max(0, int(bot.get("rating", 0)))
    wins = 8 + (rating // 55)
    matches = max(wins, wins + 5 + (rating // 110))
    losses = max(0, matches - wins)
    return {
        "total_matches": matches,
        "wins": min(wins, matches),
        "losses": losses,
        "draws": 0,
        # Public profile statistics use a 0..1 ratio.  The client is the only
        # layer that formats that ratio as a percentage.
        "win_rate": round(min(1.0, wins / max(1, matches)), 6),
        "average_match_duration_ms": 90000,
        "total_damage_dealt": int(bot.get("core_damage", 0)) * 3,
    }


def _public_player_profile_view(player_id: str) -> dict:
    """Return the public first profile page without private account controls."""
    bot = next((item for item in BOTS if str(item.get("id")) == player_id), None)
    if bot is not None:
        rating = max(0, int(bot.get("rating", 0)))
        rank = rank_stage_for_rating(rating)
        core = next(
            (item for item in CORE_TYPES if item["id"] == bot.get("core_type")),
            CORE_TYPES[0],
        )
        record = _synthetic_bot_record(bot)
        matches = record["total_matches"]
        return {
            "player_id": player_id,
            "is_bot": True,
            "display_name": bot["display_name"],
            "rating": rating,
            "highest_rating": rating,
            "rank_name_tr": rank["name_tr"],
            "operator_title": bot.get("archetype_tr", "Devre Operatörü"),
            "avatar": {"selected_avatar_id": "default", "selected_avatar_frame_id": "none", "selected_profile_background_id": "default"},
            "team": {"team_id": bot.get("team_id"), "team_name": bot.get("team_name")},
            "featured_deck": {"module_ids": list(bot.get("battle_pool_ids", ())), "matches": matches},
            "selected_core": {"id": core["id"], "name_tr": core["name_tr"], "level": 1, "rarity": core["rarity"]},
            "season": {"id": season_descriptor()["id"], "name_tr": season_descriptor()["name_tr"], "ends_at": season_descriptor()["ends_at"], "summary": {}},
            "statistics": record,
            "honors": {"rank_trophy_ids": [], "badge_ids": []},
            "visibility": {"profile": True, "avatar": False, "rewards": False, "settings": False},
        }
    try:
        profile = player_profile_service.get(player_id)
    except PlayerProfileError:
        try:
            player_data_store_service.load_player(player_id)
        except PlayerDataStoreError as exc:
            raise HTTPException(status_code=404, detail="Oyuncu profili bulunamadı.") from exc
        profile = player_profile_service.get_or_create(player_id)

    profile_view = profile.to_view()
    statistics = player_statistics_service.get_or_create(player_id).to_view()
    meta_view = meta_progression_service.view(profile)
    selected_core = next(
        (
            item
            for item in meta_view["cores"]["types"]
            if item["id"] == profile.selected_core_type
        ),
        meta_view["cores"]["types"][0],
    )
    most_used_decks = meta_view["statistics"].get("most_used_decks", [])
    featured_deck = (
        dict(most_used_decks[0])
        if most_used_decks
        else {
            "module_ids": list(profile.preferred_battle_pool_ids),
            "matches": 0,
        }
    )
    season = season_descriptor()

    return {
        "player_id": profile.player_id,
        "display_name": profile.display_name,
        "rating": max(0, int(profile.rating)),
        "highest_rating": max(0, int(profile_view["highest_rating"])),
        "rank_name_tr": profile_view["league_name_tr"],
        "operator_title": profile_view["operator_title"],
        "avatar": {
            "selected_avatar_id": profile.selected_avatar_id,
            "selected_avatar_frame_id": profile.selected_avatar_frame_id,
            "selected_profile_background_id": profile.selected_profile_background_id,
        },
        "team": {
            "team_id": profile.team_id,
            "team_name": profile.team_name,
        },
        "featured_deck": featured_deck,
        "selected_core": {
            "id": selected_core["id"],
            "name_tr": selected_core["name_tr"],
            "level": selected_core["level"],
            "rarity": selected_core["rarity"],
        },
        "season": {
            "id": season["id"],
            "name_tr": season["name_tr"],
            "ends_at": season["ends_at"],
            "summary": profile_view["season_summary"],
        },
        "statistics": {
            "total_matches": statistics["total_matches"],
            "wins": statistics["wins"],
            "losses": statistics["losses"],
            "draws": statistics["draws"],
            "win_rate": statistics["win_rate"],
            "average_match_duration_ms": statistics["average_match_duration_ms"],
            "total_damage_dealt": statistics["total_damage_dealt"],
        },
        # Devre Koleksiyonu ziyaretçilere de açıktır.
        "honors": {
            "rank_trophy_ids": list(profile.unlocked_rank_trophy_ids),
            "badge_ids": list(profile.unlocked_badge_ids),
        },
        "visibility": {
            "profile": True,
            "avatar": False,
            "rewards": False,
            "settings": False,
        },
    }


@app.get("/public-profiles/{player_id}")
@persistent_operation
def get_public_player_profile(player_id: str) -> dict:
    return _public_player_profile_view(player_id)


def _public_team_profile_view(team_id: str) -> dict:
    """Return a read-only team profile for both player and canonical AI teams."""
    clean_team_id = str(team_id or "").strip()
    ai_members = [
        bot for bot in BOTS
        if str(bot.get("team_id") or "").strip() == clean_team_id
    ]

    members: list[dict] = []
    if ai_members:
        team_name = str(ai_members[0].get("team_name") or "Takım")
        member_limit = 30
        appearance = team_appearance_for_seed(clean_team_id)
        for bot in ai_members:
            record = _synthetic_bot_record(bot)
            members.append({
                "player_id": bot["id"],
                "display_name": bot["display_name"],
                "trophies": max(0, int(bot.get("rating", 0))),
                "role": "member",
                "online": True,
                "is_bot": True,
                "rank_name_tr": rank_stage_for_rating(int(bot.get("rating", 0)))["name_tr"],
                "operator_title": bot.get("archetype_tr", "Devre Operatörü"),
                "statistics": record,
            })
    else:
        try:
            team = team_service.get_team(clean_team_id)
        except TeamServiceError as exc:
            raise HTTPException(status_code=404, detail="Takım profili bulunamadı.") from exc
        team_name = str(team.get("name") or "Takım")
        member_limit = max(1, int(team.get("member_limit", 30)))
        appearance = team_appearance(team.get("cosmetics"))
        online_ids = set(player_profile_service._profiles)
        for member_id in team.get("member_ids", []):
            profile = _team_member_profile(member_id)
            statistics = player_statistics_service.get_or_create(member_id).to_view()
            members.append({
                "player_id": member_id,
                "display_name": profile.display_name,
                "trophies": max(0, int(profile.rating)),
                "role": "owner" if member_id == team.get("owner_id") else "member",
                "online": member_id in online_ids,
                "is_bot": False,
                "rank_name_tr": profile.league_name_tr,
                "operator_title": profile.to_view()["operator_title"],
                "statistics": {
                    "total_matches": max(0, int(statistics["total_matches"])),
                    "wins": max(0, int(statistics["wins"])),
                    "losses": max(0, int(statistics["losses"])),
                    "draws": max(0, int(statistics["draws"])),
                    "win_rate": max(0.0, min(1.0, float(statistics["win_rate"]))),
                    "average_match_duration_ms": max(0, int(statistics["average_match_duration_ms"])),
                    "total_damage_dealt": max(0, int(statistics["total_damage_dealt"])),
                },
            })

    members.sort(key=lambda item: (-item["trophies"], item["display_name"].casefold()))
    if ai_members and members:
        members[0]["role"] = "owner"
    for position, member in enumerate(members, start=1):
        member["position"] = position

    total_matches = sum(member["statistics"]["total_matches"] for member in members)
    total_wins = sum(member["statistics"]["wins"] for member in members)
    total_losses = sum(member["statistics"]["losses"] for member in members)
    total_draws = sum(member["statistics"]["draws"] for member in members)
    total_trophies = sum(member["trophies"] for member in members)

    competition = _events_view()
    tournament_row = next(
        (
            row for row in competition["team_tournament"]["standings"]
            if row["team_id"] == clean_team_id
        ),
        None,
    )
    return {
        "team_id": clean_team_id,
        "name": team_name,
        "appearance": appearance,
        "member_count": len(members),
        "member_limit": member_limit,
        "total_trophies": total_trophies,
        "average_trophies": round(total_trophies / max(1, len(members))),
        "highest_member_trophies": max((member["trophies"] for member in members), default=0),
        "members": members,
        "statistics": {
            "total_matches": total_matches,
            "wins": total_wins,
            "losses": total_losses,
            "draws": total_draws,
            "win_rate": round(min(1.0, total_wins / max(1, total_matches)), 6),
        },
        "tournament": {
            "position": tournament_row.get("position") if tournament_row else None,
            "points": tournament_row.get("points", 0) if tournament_row else 0,
            "qualified_member_count": tournament_row.get("qualified_member_count", 0) if tournament_row else 0,
            "minimum_reward_points": competition["team_tournament"]["minimum_reward_points"],
        },
    }


@app.get("/team-profiles/{team_id}")
@persistent_operation
def get_public_team_profile(team_id: str) -> dict:
    return _public_team_profile_view(team_id)


@app.get("/leaderboards")
@persistent_operation
def get_leaderboards(player_id: str | None = None) -> dict:
    players = [row for row in _leaderboard_profile_rows()
               if ranking_eligible(row["player_id"], is_bot=row.get("is_bot"), moment=datetime.now(timezone.utc))]
    teams: dict[str, dict] = {}
    for player in players:
        team_id = str(player.get("team_id") or "").strip()
        team_name = str(player.get("team_name") or "").strip()
        if not team_id or not team_name:
            continue
        team = teams.setdefault(
            team_id,
            {
                "team_id": team_id,
                "team_name": team_name,
                "member_count": 0,
                "value": 0,
            },
        )
        team["member_count"] += 1
        team["value"] += int(player["rating"])

    ordered_teams = sorted(
        teams.values(),
        key=lambda row: (
            -row["value"],
            row["team_name"].casefold(),
            row["team_id"],
        ),
    )[:100]
    trophy_groups: dict[str, dict] = {}
    for player in players:
        stage = rank_stage_for_rating(player["rating"])
        group = trophy_groups.setdefault(
            stage["id"],
            {
                "id": stage["id"],
                "name_tr": stage["name_tr"],
                "minimum_rating": int(stage["minimum_rating"]),
                "players": [],
            },
        )
        group["players"].append(player)
    ordered_groups = [
        {
            **{key: value for key, value in group.items() if key != "players"},
            "standings": _ranked_player_rows(group["players"], "rating"),
        }
        for group in sorted(trophy_groups.values(), key=lambda item: item["minimum_rating"])
    ]
    viewer_group = None
    if player_id:
        viewer = next(
            (player for player in players if player["player_id"] == player_id),
            None,
        )
        if viewer is not None:
            viewer_stage_id = rank_stage_for_rating(viewer["rating"])["id"]
            viewer_group = next(
                (group for group in ordered_groups if group["id"] == viewer_stage_id),
                None,
            )
    return {
        "season": season_descriptor(),
        "top_five_rewards": [period_reward("season_leaderboard", season_descriptor()["id"], item["position"], item) for item in LEADERBOARD_PRIZES[:5]],
        "top_ten_rewards": [period_reward("season_leaderboard", season_descriptor()["id"], item["position"], item) for item in LEADERBOARD_PRIZES],
        "trophies": _ranked_player_rows(players, "rating"),
        "trophy_groups": ordered_groups,
        "viewer_trophy_group": viewer_group,
        "core_damage": _ranked_player_rows(players, "core_damage"),
        "teams": [
            {**row, "position": index}
            for index, row in enumerate(ordered_teams, start=1)
        ],
    }


def _real_competition_profiles() -> list:
    player_ids = set(player_profile_service._profiles)
    player_ids.update(snapshot.player_id for snapshot in player_data_repository.list_snapshots())
    return [_team_member_profile(player_id) for player_id in sorted(player_ids) if competition_eligible(player_id)]


def _queue_competition_reward(profile, *, source: str, period_id: str, position: int, prize: dict, team_id: str | None = None, frozen=False) -> bool:
    eligible = player_features_eligible if source == "team_tournament" else competition_eligible
    if not eligible(profile.player_id):
        return False
    message_id = f"{source}:{period_id}:{profile.player_id}"
    if any(receipt.get('message_id') == message_id for receipt in profile.reward_inbox_receipts.values()):
        return False
    if any(item.get("message_id") == message_id for item in profile.reward_inbox):
        return False
    prize = dict(prize) if frozen else period_reward(source, period_id, position, prize)
    from .season_entitlements import fingerprint
    reward_hash = fingerprint(dict(source=source, period_id=period_id, position=int(position), team_id=team_id, chest=prize))
    source_names = {
        "season_leaderboard": "Sezon Lider Panosu",
        "weekly_tournament": "Haftalık Devre Turnuvası",
        "team_tournament": "Takımlar Arası Turnuva",
        gate_daily.SOURCE: "Günün Koşusu",
    }
    profile.reward_inbox.append({
        "message_id": message_id,
        "source": source,
        "period_id": period_id,
        "position": int(position),
        "title_tr": f"{source_names[source]} · {position}. sıra",
        "body_tr": "Sıralama kapandı. Ödül kasan teslim edilmeyi bekliyor.",
        "status": "unclaimed",
        "team_id": team_id,
        "chest": dict(prize),
        "reward_revision": 1,
        "reward_content_hash": reward_hash,
    })
    return True


def _scheduled_gate_daily_pass():
    moment = player_profile_service.now()

    def deliver(owner, day, position, prizes):
        if player_data_repository.load(owner) is None:
            return
        profile = _team_member_profile(owner)
        prize = {'chest_tier': 'bronze', 'chest_name_tr': 'Günün Koşusu Kasası', **prizes}
        previous = profile.reward_inbox.copy()
        if _queue_competition_reward(profile, source=gate_daily.SOURCE, period_id=day,
                                     position=position, prize=prize, frozen=True):
            try:
                persist_player_data(owner)
            except BaseException:
                profile.reward_inbox = previous
                raise

    with PERSISTENT_STATE.lock:
        if not gate_daily.has_due(team_service, moment):
            return
        with _pending_results_barrier(), _persistent_operation(), REWARD_INBOX_LOCK:
            gate_daily.close_due(team_service, moment, deliver, competition_eligible)


def _scheduled_first_season_pass():
    """Recover all due S1 closings without requiring an online player.

    Uses the same worker ownership, pending-result barrier, transaction and
    durable closure witnesses as HTTP operations. A crash safely retries.
    """
    from .competition_control import confirm_s1_closeout
    from .first_season_profile import PROFILE
    current = datetime.now(timezone.utc)
    if PROFILE.get('status') != 'published' or not configured_start() or current < configured_start():
        return
    with PERSISTENT_STATE.lock, _pending_results_barrier(), _persistent_operation(), REWARD_INBOX_LOCK:
        from datetime import timedelta
        start = configured_start()
        due = []
        for index in range(4):
            week_start = start + timedelta(days=7 * index)
            if current >= week_start + timedelta(days=7):
                year, week, _ = week_start.isocalendar()
                due.append(f'weekly_tournament:{year}-W{week:02d}')
        season_ended = current >= start + timedelta(days=28)
        if season_ended:
            due.append('season_leaderboard:' + PROFILE['season_id'])
            if configured_start(team=True):
                due.append('team_tournament:' + configured_start(team=True).date().isoformat())
        state = team_service.competition_reward_state()
        pending = any(key not in state['closures'] for key in due)
        needs_receipt = season_ended and configured_start(team=True) and PROFILE['season_id'] not in state['season_settlements']
        if pending or needs_receipt:
            profiles = _real_competition_profiles()
            if pending:
                _settle_first_season_rewards(profiles, current)
            for profile in profiles:
                persist_player_data(profile.player_id)
            state = team_service.competition_reward_state()
        verified = season_ended and all(key in state['closures'] for key in due)
        if verified and needs_receipt:
            team_service.record_competition_season_settlement(PROFILE['season_id'], current)
    if RUNTIME_STRICT and verified:
        confirm_s1_closeout()


def _close_competition_snapshot(by_player, source, period, rows, base, enough=True):
    # Immutable content is resolved against the original period, once.
    previous = team_service.competition_reward_state()['closures'].get(f'{source}:{period}')
    if previous is None:
        prizes = [period_reward(source, period, item['position'], item) for item in base]
        previous = team_service.close_competition_period(source, period, rows, prizes, minimum_met=enough)
    prizes = {int(prize['position']): prize for prize in previous['prizes']}
    for row in previous['standings']:
        position = int(row['position'])
        if source == 'team_tournament':
            recipients = [] if row['is_ai'] else [member['player_id'] for member in row['members']
                if member['contribution_points'] >= TEAM_TOURNAMENT_MINIMUM_POINTS]
        else:
            recipients = [] if row['is_bot'] else [row['player_id']]
        for recipient in recipients:
            winner = by_player.get(recipient)
            if winner is None and source == "team_tournament" and owner_account(recipient):
                winner = _team_member_profile(recipient)
            if winner is None:
                continue
            changed = False
            if source == 'weekly_tournament':
                witness = dict(revision=2, standings_hash=previous['content_hash'],
                    position=position, participant_count=len(previous['standings']), minimum_met=previous['minimum_met'])
                changed = winner.weekly_reward_closures.get(period) != witness
                winner.weekly_reward_closures[period] = witness
            if (previous['minimum_met'] and position in prizes
                    and (source != 'weekly_tournament' or row['matches'] > 0)):
                changed |= _queue_competition_reward(winner, source=source, period_id=period, position=position,
                    prize=prizes[position], team_id=row.get('team_id'), frozen=True)
            if changed:
                persist_player_data(recipient)


def _settle_first_season_rewards(profiles, moment):
    """Close S1 with AI in their actual positions, even with no human entrants."""
    from .first_season_profile import PROFILE
    from datetime import timedelta
    if not first_season_bots(period_id=PROFILE['season_id']):
        return
    start = datetime.fromisoformat(PROFILE['starts_at'].replace('Z', '+00:00'))
    by_player = {profile.player_id: profile for profile in profiles}
    players = _leaderboard_profile_rows()


    for index in range(4):
        week_start = start + timedelta(days=index * 7)
        end = week_start + timedelta(days=7)
        if moment < end:
            continue
        final = end - timedelta(microseconds=1)
        year, week, _ = week_start.isocalendar()
        rows = weekly_standings(players, final)
        _close_competition_snapshot(by_player, 'weekly_tournament', f'{year}-W{week:02d}', rows, WEEKLY_PRIZES,
              enough=len(rows) >= minimum_participants())

    if moment >= start + timedelta(days=28):
        rows = [dict(player_id=row['player_id'], rating=row['rating'], is_bot=True)
                for row in players if row.get('is_bot')]
        for profile in profiles:
            archive = next((item for item in profile.season_archives
                if str(item.get('season_id') or item.get('id')) == PROFILE['season_id']), None)
            if archive is not None:
                rows.append(dict(player_id=profile.player_id, rating=int(archive.get('final_rating', 0)), is_bot=False))
        rows.sort(key=lambda row: (-row['rating'], row['player_id']))
        rows = [dict(row, position=index) for index, row in enumerate(rows, 1)]
        _close_competition_snapshot(by_player, 'season_leaderboard', PROFILE['season_id'], rows, LEADERBOARD_PRIZES)

    team_start = configured_start(team=True)
    if team_start and first_season_bots(team_start, team=True):
        period = team_tournament_period_id(team_start)
        if moment >= team_tournament_calendar(period)['ends_at']:
            rows = _team_tournament_final_standings(period)
            _close_competition_snapshot(by_player, 'team_tournament', period, rows, TEAM_PRIZES,
                  enough=len(rows) >= minimum_participants(team=True))


def _scheduled_followup_pass(moment=None):
    """Close reviewed S2+ periods even when no player signs in at rollover."""
    from datetime import timedelta
    from .competition_control import confirm_followup_closeout, released_season_content
    from .liveops_calendar import expected_sources, load_calendar, utc

    now = moment or datetime.now(timezone.utc)
    for period in sorted(load_calendar().periods.values(), key=lambda item: item['season_number']):
        start, end = utc(period['starts_at']), utc(period['ends_at'])
        if now < start + timedelta(days=7) or not released_season_content(period['id'], now):
            continue
        sources = expected_sources(start)
        # The road is frozen when each profile crosses the season boundary.
        due = [(source, identity, start + timedelta(days=index * 7))
               for index, (source, identity) in enumerate(sources[3:], 1)
               if now >= start + timedelta(days=index * 7)]
        if now >= end:
            due.extend((source, identity, end) for source, identity in sources[1:3])
        with PERSISTENT_STATE.lock, _pending_results_barrier(), _persistent_operation(), REWARD_INBOX_LOCK:
            state = team_service.competition_reward_state()
            pending = [item for item in due if f'{item[0]}:{item[1]}' not in state['closures']]
            needs_receipt = now >= end and period['id'] not in state['season_settlements']
            if pending or needs_receipt:
                profiles = _real_competition_profiles()
            if pending:
                by_player = {profile.player_id: profile for profile in profiles}
                players = _leaderboard_profile_rows()
                for source, identity, cutoff in pending:
                    if source == 'weekly_tournament':
                        # The existing lazy closer may already have delivered
                        # a week's prizes before this worker was installed.
                        witnesses = [(p.player_id, p.weekly_reward_closures[identity]) for p in profiles
                                     if identity in p.weekly_reward_closures]
                        if witnesses:
                            rows = [dict(player_id=owner, position=row['position'], is_bot=False)
                                    for owner, row in sorted(witnesses, key=lambda item: item[1]['position'])]
                            prizes = [period_reward(source, identity, row['position'], row) for row in WEEKLY_PRIZES]
                            team_service.close_competition_period(source, identity, rows, prizes,
                                                                  minimum_met=witnesses[0][1]['minimum_met'])
                            continue
                        rows = weekly_standings(players, cutoff - timedelta(microseconds=1))
                        _close_competition_snapshot(by_player, source, identity, rows, WEEKLY_PRIZES,
                                                    enough=len(rows) >= minimum_participants())
                    elif source == 'team_tournament':
                        rows = _team_tournament_final_standings(identity)
                        _close_competition_snapshot(by_player, source, identity, rows, TEAM_PRIZES,
                                                    enough=len(rows) >= minimum_participants(team=True))
                    else:
                        rows = [dict(player_id=p.player_id, rating=int(archive.get('final_rating', 0)), is_bot=False)
                                for p in profiles for archive in p.season_archives
                                if str(archive.get('season_id') or archive.get('id')) == identity]
                        rows.sort(key=lambda row: (-row['rating'], row['player_id']))
                        rows = [dict(row, position=index) for index, row in enumerate(rows, 1)]
                        _close_competition_snapshot(by_player, source, identity, rows, LEADERBOARD_PRIZES)
                state = team_service.competition_reward_state()
            if pending or needs_receipt:
                for profile in profiles:
                    persist_player_data(profile.player_id)
            all_closed = now >= end and all(f'{source}:{identity}' in state['closures']
                                            for source, identity, _ in due)
            if all_closed and needs_receipt:
                team_service.record_competition_season_settlement(period['id'], now)
        if all_closed:
            confirm_followup_closeout(period['id'])


def _settle_competition_rewards(player_id: str) -> None:
    """Lazily materialize ended season/week/team rewards exactly once."""
    start = configured_start()
    if not start or datetime.now(timezone.utc) < start or not player_features_eligible(player_id):
        return
    with REWARD_INBOX_LOCK:
        profiles = _real_competition_profiles()
        target = next((item for item in profiles if item.player_id == player_id), None)
        if target is None and owner_account(player_id):
            target = _team_member_profile(player_id)
        if target is None:
            return
        _settle_first_season_rewards(profiles, datetime.now(timezone.utc))
        changed = False
        current_week = weekly_cycle(datetime.now(timezone.utc))['id']
        current_season = season_descriptor()["id"]

        # Monthly general leaderboard: archived final ratings are immutable and
        # therefore safe to settle after rollover.
        for archive in target.season_archives if competition_eligible(player_id) else ():
            period_id = str(archive.get("season_id") or archive.get("id") or "")
            if not period_id or period_id == current_season or period_id == "gridshard_waiting":
                continue
            if first_season_bots(period_id=period_id):
                continue  # S1 uses the durable combined human/AI closure above.
            rows = []
            for profile in profiles:
                record = next(
                    (
                        item for item in profile.season_archives
                        if str(item.get("season_id") or item.get("id") or "") == period_id
                    ),
                    None,
                )
                if record is not None:
                    rows.append((profile.player_id, int(record.get("final_rating", 0))))
            rows.sort(key=lambda item: (-item[1], item[0]))
            position = next((index for index, row in enumerate(rows, 1) if row[0] == player_id), 0)
            if 1 <= position <= len(LEADERBOARD_PRIZES):
                changed |= _queue_competition_reward(
                    target,
                    source="season_leaderboard",
                    period_id=period_id,
                    position=position,
                    prize=dict(LEADERBOARD_PRIZES[position - 1]),
                )

        # Freeze every winner before the first re-registration can discard a
        # participant's old counters and accidentally promote another winner.
        by_player = {profile.player_id: profile for profile in profiles}
        closed_weeks = sorted({str(profile.weekly_tournament_period) for profile in profiles
                               if profile.weekly_tournament_period and profile.weekly_tournament_period < current_week})
        for weekly_period in closed_weeks:
            if any(weekly_period in profile.weekly_reward_closures for profile in profiles) or any(
                   message.get('source') == 'weekly_tournament' and message.get('period_id') == weekly_period
                   for profile in profiles for message in profile.reward_inbox):
                continue  # Durable witness: this ranking has already been closed.
            rows = sorted(
                (
                    (profile.player_id, int(profile.weekly_tournament_trophies_earned), int(profile.weekly_tournament_wins))
                    for profile in profiles
                    if profile.weekly_tournament_period == weekly_period
                    and profile.weekly_tournament_registered_period == weekly_period
                ),
                key=lambda item: (-item[1], -item[2], item[0]),
            )
            from .season_entitlements import fingerprint
            closing_hash = fingerprint(dict(period_id=weekly_period, standings=rows))
            enough = len(rows) >= minimum_participants()
            for position, row in enumerate(rows, 1):
                winner = by_player[row[0]]
                winner.weekly_reward_closures[weekly_period] = dict(revision=1, standings_hash=closing_hash,
                    position=position, participant_count=len(rows), minimum_met=enough)
                if enough and position <= len(WEEKLY_PRIZES) and winner.weekly_tournament_matches > 0:
                    _queue_competition_reward(
                        winner, source='weekly_tournament', period_id=weekly_period, position=position,
                        prize=dict(WEEKLY_PRIZES[position - 1]))
                persist_player_data(winner.player_id)

        # Takım turnuvası dönemin 4. haftası bitince sona erer. Ödül ekrandaki
        # sıralamayla aynı hesaptan gelir: oyuncunun kayıtlı kadrosunda olduğu
        # takım ilk üçteyse ve katkısı en az 4 puansa kasası kuyruğa girer.
        for team_period in _team_tournament_periods_to_settle(target, datetime.now(timezone.utc)):
            standings = _team_tournament_final_standings(team_period)
            team_row = next(
                (
                    row for row in standings
                    if not row["is_ai"]
                    and any(member["player_id"] == player_id for member in row["members"])
                ),
                None,
            )
            if team_row is None or not 1 <= team_row["position"] <= len(TEAM_PRIZES):
                continue
            member = next(item for item in team_row["members"] if item["player_id"] == player_id)
            if member["contribution_points"] < TEAM_TOURNAMENT_MINIMUM_POINTS:
                continue
            changed |= _queue_competition_reward(
                target,
                source="team_tournament",
                period_id=team_period,
                position=team_row["position"],
                prize=dict(TEAM_PRIZES[team_row["position"] - 1]),
                team_id=team_row["team_id"],
            )
        if changed:
            persist_player_data(player_id)


def _inbox_invitations(profile) -> list[dict]:
    """Bekleyen ve kabul edilip henüz bitmemiş kupasız savaş davetleri."""
    player_id = profile.player_id
    items: list[dict] = []
    for invite in reversed(profile.social_battle_invites[-50:]):
        status = str(invite.get("status") or "")
        incoming = invite.get("opponent_id") == player_id
        if status == "pending" and not incoming:
            continue
        if status not in {"pending", "accepted"}:
            continue
        if status == "accepted" and not _battle_session_open(invite.get("battle_session_id")):
            continue
        peer_id = invite.get("challenger_id") if incoming else invite.get("opponent_id")
        peer_name = invite.get("challenger_name") if incoming else invite.get("opponent_name")
        items.append({
            "invitation_id": str(invite.get("invite_id")),
            "kind": "friend_battle",
            "status": status,
            "incoming": incoming,
            "peer_id": peer_id,
            "peer_name": peer_name or "Oyuncu",
            "battle_session_id": invite.get("battle_session_id"),
            "players": [invite.get("challenger_id"), invite.get("opponent_id")],
            "created_at": invite.get("created_at"),
        })
    team = team_service.team_for_player(player_id)
    if team:
        names = {
            member_id: _team_member_profile(member_id).display_name
            for member_id in team.get("member_ids", [])
        }
        for challenge in reversed(team.get("training_challenges", [])[-50:]):
            status = str(challenge.get("status") or "")
            incoming = challenge.get("opponent_id") == player_id
            outgoing = challenge.get("challenger_id") == player_id
            if not (incoming or outgoing):
                continue
            if status == "pending" and not incoming:
                continue
            if status not in {"pending", "accepted"}:
                continue
            if status == "accepted" and not _battle_session_open(challenge.get("battle_session_id")):
                continue
            peer_id = challenge.get("challenger_id") if incoming else challenge.get("opponent_id")
            items.append({
                "invitation_id": str(challenge.get("challenge_id")),
                "kind": "team_training",
                "status": status,
                "incoming": incoming,
                "team_id": team.get("team_id"),
                "peer_id": peer_id,
                "peer_name": names.get(peer_id, "Takım üyesi"),
                "battle_session_id": challenge.get("battle_session_id"),
                "players": [challenge.get("challenger_id"), challenge.get("opponent_id")],
                "created_at": challenge.get("created_at"),
            })
    return items[:MAILBOX_AREA_LIMIT]


def _inbox_notices(profile, *, include_dismissed: bool = False) -> list[dict]:
    seen = set(profile.seen_inbox_notice_ids)
    moment = player_profile_service.now()
    notices = active_update_notices(moment)
    notices.extend(system_inbox_announcements(VERSION, moment))
    notices.extend(active_season_transition_notices(moment, team_service.competition_season_settlements))
    # Güncelleme notları eskiden yeniye sıralıdır; sınır aşılırsa en eskiler düşer.
    if not include_dismissed:
        dismissed = set(profile.dismissed_inbox_notice_ids)
        notices = [item for item in notices if item["notice_id"] not in dismissed][-MAILBOX_AREA_LIMIT:]
    # Keep the newest retained message at the top (2.2.1, then 2.2.0).
    notices.reverse()
    for notice in notices:
        notice["seen"] = notice["notice_id"] in seen
    return notices


def _team_notification_summary(profile) -> dict:
    """Takım lideri için bekleyen başvuru sayısı; diğer oyuncular için sıfır."""
    pending = 0
    is_owner = False
    if getattr(profile, "team_id", None):
        team = team_service.team_for_player(profile.player_id)
        if team and team.get("owner_id") == profile.player_id:
            is_owner = True
            pending = len(team.get("application_ids", []))
    return {"is_owner": is_owner, "pending_applications": pending}


def _reward_inbox_view(profile) -> dict:
    messages, purchases = mailbox_messages(profile)
    invitations = _inbox_invitations(profile)
    notices = _inbox_notices(profile)
    unclaimed_count = sum(item.get("status") == "unclaimed" for item in messages)
    actionable_invitations = sum(
        1 for item in invitations
        if item["incoming"] and item["status"] == "pending"
    )
    return {
        "player_id": profile.player_id,
        "messages": messages,
        "purchases": purchases,
        "unclaimed_count": unclaimed_count,
        "universal_module_shards": int(profile.universal_module_shards),
        "invitations": invitations,
        "notices": notices,
        "announcement": pending_announcement(profile, VERSION, player_profile_service.now()),
        "team": _team_notification_summary(profile),
        "unread_count": (
            unclaimed_count
            + actionable_invitations
            + sum(not item["seen"] for item in notices)
            + sum(not item["seen"] for item in purchases)
        ),
    }


@app.post("/profile/{player_id}/reward-inbox/notices/seen")
@persistent_operation
def mark_reward_inbox_notices_seen(player_id: str, request: InboxNoticeSeenRequest) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    with _store_economy_transaction(player_id), REWARD_INBOX_LOCK:
        profile = _team_member_profile(player_id)
        current = [item["notice_id"] for item in _inbox_notices(profile)]
        current.extend(item["notice_id"] for item in mailbox_messages(profile)[1])
        wanted = [value for value in request.notice_ids if value in current] if request.notice_ids else current
        previous = profile.seen_inbox_notice_ids
        seen = tuple(dict.fromkeys((*previous, *wanted)))
        if seen != previous:
            profile.seen_inbox_notice_ids = seen
            try:
                persist_player_data(player_id)
            except BaseException:
                profile.seen_inbox_notice_ids = previous
                raise
        return _reward_inbox_view(profile)


@app.get("/profile/{player_id}/reward-inbox")
@persistent_operation
def get_reward_inbox(player_id: str) -> dict:
    _settle_competition_rewards(player_id)
    return _reward_inbox_view(_team_member_profile(player_id))


@app.post("/profile/{player_id}/release-announcements/{notice_id}/acknowledge")
@persistent_operation
def acknowledge_release_announcement(player_id: str, notice_id: str) -> dict:
    with _store_economy_transaction(player_id), REWARD_INBOX_LOCK:
        profile = _team_member_profile(player_id)
        if notice_id not in profile.acknowledged_announcement_ids:
            if not can_acknowledge(notice_id, player_profile_service.now()):
                raise HTTPException(status_code=404, detail="Duyuru artık yayında değil.")
            previous = profile.acknowledged_announcement_ids, profile.seen_inbox_notice_ids
            try:
                profile.acknowledged_announcement_ids = (*profile.acknowledged_announcement_ids, notice_id)
                profile.seen_inbox_notice_ids = tuple(dict.fromkeys((*profile.seen_inbox_notice_ids, notice_id)))
                persist_player_data(player_id)
            except BaseException:
                profile.acknowledged_announcement_ids, profile.seen_inbox_notice_ids = previous
                raise
        return _reward_inbox_view(profile)


@app.post("/profile/{player_id}/reward-inbox/messages/dismiss")
@persistent_operation
def dismiss_reward_inbox_messages(player_id: str, request: InboxDismissRequest) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    if request.category not in {"purchase", "system"}:
        raise HTTPException(status_code=422, detail="Toplanmamış sandıklar ve savaş davetleri silinmez.")
    if request.all_in_category and (request.restore or request.notice_ids):
        raise HTTPException(status_code=422, detail="Geçersiz mesaj silme isteği.")
    if not request.all_in_category and not request.notice_ids:
        raise HTTPException(status_code=422, detail="Silinecek mesaj seçilmedi.")
    # Ödül toplamayla aynı kilit sırası/transaction; eşzamanlı ödeme veya iade
    # cüzdanını eski profil kaydıyla ezmeyiz. Yalnız görünürlük kimlikleri değişir.
    with _store_economy_transaction(player_id), REWARD_INBOX_LOCK:
        profile = _team_member_profile(player_id)
        if request.category == "purchase":
            eligible = {str(item["message_id"]) for item in profile.reward_inbox
                        if item.get("category") == "purchase" and item.get("message_id")}
        else:
            eligible = {item["notice_id"] for item in _inbox_notices(profile, include_dismissed=True)}
        wanted = sorted(eligible) if request.all_in_category else list(dict.fromkeys(request.notice_ids))
        if any(identity not in eligible for identity in wanted):
            raise HTTPException(status_code=404, detail="Mesaj bulunamadı.")
        dismissed = set(profile.dismissed_inbox_notice_ids)
        # Geri al yalnız son işlemi tersine çevirir; daha önce silinmiş
        # mesajlar yeni toplu silmenin geri alma listesine karışmaz.
        changed = sorted(set(wanted) & dismissed if request.restore else set(wanted) - dismissed)
        if request.restore:
            dismissed.difference_update(wanted)
        else:
            dismissed.update(wanted)
        profile.dismissed_inbox_notice_ids = tuple(sorted(dismissed))
        persist_player_data(player_id)
        return {**_reward_inbox_view(profile), "changed_notice_ids": changed, "restored": request.restore}


@app.post("/profile/{player_id}/reward-inbox/{message_id}/claim")
@persistent_operation
def claim_reward_inbox_item(player_id: str, message_id: str, request: MetaOperationRequest, chest_delivery: str = "") -> dict:
    if chest_delivery not in {'', 'open'}:
        raise HTTPException(status_code=422, detail="Geçersiz sandık teslim biçimi.")
    with _store_economy_transaction(player_id), REWARD_INBOX_LOCK:
        stored = _team_member_profile(player_id)
        # Stage the whole collect/open on an isolated profile, even in local
        # file mode. Validation failure cannot consume mail or grant half a crate.
        profile = deepcopy(stored)
        replayed = False
        if request.request_id in profile.reward_inbox_receipts:
            receipt = dict(profile.reward_inbox_receipts[request.request_id])
            if receipt.get("message_id") != message_id:
                raise HTTPException(status_code=409, detail="Talep kimliği farklı bir ödüle ait.")
            replayed = True
        else:
            message = next((item for item in profile.reward_inbox if item.get("message_id") == message_id), None)
            if message is None:
                raise HTTPException(status_code=404, detail="Ödül mesajı bulunamadı.")
            if message.get("status") != "unclaimed":
                previous = next((item for item in profile.reward_inbox_receipts.values() if item.get("message_id") == message_id), None)
                if not previous:
                    raise HTTPException(status_code=422, detail="Bu ödül daha önce alındı.")
                receipt = dict(previous)
                replayed = True
            else:
                try:
                    receipt = collect_chest(profile, message, request.request_id, datetime.now(timezone.utc).isoformat())
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail=str(exc)) from exc
        opened = None
        if chest_delivery == 'open':
            chest_id = receipt['chest']['chest_id']
            opened = next((dict(r) for r in profile.chest_receipts.values() if r.get('chest_id') == chest_id), None)
            if opened is None:
                try:
                    opened = meta_progression_service.open_chest(profile, chest_id, 'inbox-open:' + hashlib.sha256(message_id.encode()).hexdigest())
                except MetaProgressionError as exc:
                    raise HTTPException(status_code=422, detail=str(exc)) from exc
            _complete_chest_team_rewards(opened)
        # A retry with a new request ID still replays the original collect.
        # Do not grow the player's economic state with aliases of that receipt.
        if not replayed:
            profile.reward_inbox_receipts[request.request_id] = dict(receipt)
        # The file-backed repository also needs rollback when saving fails.
        # Staging gives us the original field references without a second copy.
        previous = {name: getattr(stored, name) for name in stored.__dataclass_fields__}
        for name in previous:
            setattr(stored, name, getattr(profile, name))
        try:
            persist_player_data(player_id)
        except BaseException:
            for name, value in previous.items():
                setattr(stored, name, value)
            raise
        result = {**_reward_inbox_view(stored), "receipt": receipt, "profile": stored.to_view(), "replayed": replayed}
        if opened is not None:
            result['opened_receipt'] = opened
        return result


def _team_member_profile(player_id: str):
    if RUNTIME_STRICT:
        PERSISTENT_STATE.touch(player_id)
    if player_id not in player_profile_service._profiles:
        snapshot = player_data_repository.load(player_id)
        if snapshot is not None:
            player_data_store_service.load_player(player_id)
    return player_profile_service.get_or_create(player_id)


def _social_player_summary(player_id: str) -> dict:
    profile = _team_member_profile(player_id)
    return {
        "player_id": profile.player_id,
        "is_bot": False,
        "display_name": profile.display_name,
        "rating": max(0, int(profile.rating)),
        "rank_name_tr": profile.league_name_tr,
        "team_id": profile.team_id,
        "team_name": profile.team_name,
        "online": runtime_coordinator.player_online(player_id) if RUNTIME_STRICT else player_id in player_profile_service._profiles,
        "avatar": {
            "selected_avatar_id": profile.selected_avatar_id,
            "selected_avatar_frame_id": profile.selected_avatar_frame_id,
        },
    }


def _replace_tuple(profile, attribute: str, values) -> None:
    setattr(profile, attribute, tuple(dict.fromkeys(str(value) for value in values if value)))


def _battle_session_finished(session_id: str | None) -> bool:
    if not session_id:
        return False
    try:
        session = pvp_service.get_session(str(session_id))
    except PvPSessionError:
        return False
    status = getattr(session.engine.state.status, "value", session.engine.state.status)
    return str(status) == "finished"


def _battle_session_open(session_id: str | None) -> bool:
    """Oturum hâlâ kayıtlı ve bitmemişse True (süresi dolan oturum kapalıdır)."""
    if not session_id:
        return False
    try:
        session = pvp_service.get_session(str(session_id))
    except PvPSessionError:
        return False
    status = getattr(session.engine.state.status, "value", session.engine.state.status)
    return str(status) != "finished"


def _complete_social_battle_invites(session_id: str) -> bool:
    clean_session_id = str(session_id or "").strip()
    if not clean_session_id:
        return False
    if RUNTIME_STRICT:
        with SOCIAL_LOCK:
            affected = _postgres_social_runtime().close_sessions(session_id=clean_session_id)
            for owner_id in affected:
                player_data_store_service.load_player(owner_id)
            return bool(affected)
    changed = False
    with SOCIAL_LOCK:
        candidates = set(player_profile_service._profiles)
        candidates.update(snapshot.player_id for snapshot in player_data_repository.list_snapshots())
        for owner_id in candidates:
            profile = _team_member_profile(owner_id)
            owner_changed = False
            for item in profile.social_battle_invites:
                if (
                    item.get("battle_session_id") == clean_session_id
                    and item.get("status") == "accepted"
                ):
                    item["status"] = "completed"
                    owner_changed = True
                    changed = True
            if owner_changed:
                persist_player_data(owner_id)
    return changed


def _direct_message_conversations(profile) -> list[dict]:
    """Oyuncunun sohbet listesi: karşı oyuncu, son mesaj ve okunmamış sayısı."""
    try:
        rows = platform_service.conversations(
            profile.player_id,
            legacy_seen_at=int(profile.direct_messages_seen_at or 0),
        )
    except Exception:
        return []
    friend_ids = set(profile.friend_ids)
    blocked_ids = set(profile.blocked_player_ids)
    conversations = []
    for row in rows:
        if row["peer_id"] in blocked_ids:
            continue
        try:
            peer = _social_player_summary(row["peer_id"])
        except Exception:
            continue
        conversations.append({
            **row,
            "peer": peer,
            "is_friend": row["peer_id"] in friend_ids,
        })
        if len(conversations) >= 100:
            break
    return conversations


def _social_view(player_id: str) -> dict:
    profile = _team_member_profile(player_id)
    if RUNTIME_STRICT:
        for stored in tuple(profile.social_battle_invites):
            if stored.get("status") == "accepted" and _battle_session_finished(stored.get("battle_session_id")):
                _complete_social_battle_invites(stored["battle_session_id"])
        profile = _team_member_profile(player_id)
    invitations = []
    changed = False
    for stored in profile.social_battle_invites[-50:]:
        item = dict(stored)
        if item.get("status") == "accepted" and _battle_session_finished(item.get("battle_session_id")):
            item["status"] = "completed"
            stored["status"] = "completed"
            changed = True
        invitations.append(item)
    if changed:
        persist_player_data(player_id)
    # Ebeveyn ayarı kapalıysa sohbetler ve arkadaşlık istekleri gösterilmez.
    social_closed = platform_service.social_closed(player_id)
    conversations = [] if social_closed else _direct_message_conversations(profile)
    unread_messages = sum(int(item["unread_count"]) for item in conversations)
    pending_battle_invites = sum(
        1 for item in invitations
        if item.get("status") == "pending" and item.get("opponent_id") == player_id
    )
    return {
        "player_id": player_id,
        "friend_limit": 100,
        "social_closed": social_closed,
        "notifications": {
            "incoming_requests": 0 if social_closed else len(profile.incoming_friend_request_ids),
            "battle_invites": pending_battle_invites,
            "unread_messages": unread_messages,
        },
        "friends": [_social_player_summary(value) for value in profile.friend_ids],
        "incoming_requests": [] if social_closed else [
            _social_player_summary(value)
            for value in profile.incoming_friend_request_ids
        ],
        "outgoing_requests": [] if social_closed else [
            _social_player_summary(value)
            for value in profile.outgoing_friend_request_ids
        ],
        "battle_invites": invitations,
        "conversations": conversations,
    }


def _create_unranked_social_session(
    session_id: str,
    player_a_id: str,
    player_b_id: str,
    *,
    match_type: str,
) -> dict:
    try:
        session = pvp_service.get_session(session_id)
    except PvPSessionError:
        session = pvp_service.create_session(
            session_id,
            setup_required=True,
            auto_start_when_ready=True,
            match_type=match_type,
            season_id=season_descriptor()["id"],
            ranked_eligible=False,
            normalized=True,
        )
    for player_id in (player_a_id, player_b_id):
        profile = _team_member_profile(player_id)
        pvp_service.join(session_id, player_id, display_name=profile.display_name)
        attach_player_progression_to_session(session_id, player_id)
    return {
        "session_id": session.session_id,
        "players": [player_a_id, player_b_id],
        "opponent_type": "human",
        "match_type": match_type,
        "ranked_eligible": False,
        "rewards_enabled": False,
    }


@app.get("/social/{player_id}")
@persistent_operation
def get_social_view(player_id: str) -> dict:
    return _social_view(player_id)


@app.get("/players/search")
@persistent_operation
def search_players(
    player_id: str = Query(...),
    q: str = Query("", min_length=1, max_length=24),
) -> dict:
    viewer = _team_member_profile(player_id)
    needle = " ".join(str(q).strip().split()).casefold()
    excluded = {
        player_id,
        *viewer.friend_ids,
        *viewer.incoming_friend_request_ids,
        *viewer.outgoing_friend_request_ids,
        *viewer.blocked_player_ids,
    }
    rows = []
    for row in _leaderboard_profile_rows():
        candidate_id = str(row.get("player_id", ""))
        if row.get("is_bot") or candidate_id in excluded:
            continue
        if needle not in str(row.get("display_name", "")).casefold():
            continue
        rows.append(_social_player_summary(candidate_id))
        if len(rows) >= 20:
            break
    return {"query": q, "players": rows}


def _postgres_social_runtime() -> PostgresSocialRuntime:
    return PostgresSocialRuntime(postgres_pool, platform_service, boot_id=RUNTIME_BOOT_ID)


def _social_workflow_http_error(exc: SocialTransactionError) -> HTTPException:
    messages = {
        "player_missing": (404, "Kayıtlı oyuncu bulunamadı."),
        "invite_missing": (404, "Arkadaş savaşı daveti bulunamadı."),
        "invalid_request_id": (422, "Geçerli bir işlem kimliği gerekli; istemciyi güncelle."),
        "invalid_social_operation": (422, "Geçerli bir oyuncu ve işlem seç."),
        "blocked_relation": (422, "Bu oyuncuyla arkadaşlık isteği kullanılamıyor."),
        "friend_limit": (422, "Arkadaş sınırı 100 oyuncudur."),
        "request_missing": (422, "Bekleyen arkadaşlık isteği bulunamadı."),
        "friendship_required": (422, "Bu işlem için önce arkadaş olmalısınız."),
        "invite_closed": (409, "Bu davet artık beklemede değil."),
        "invite_code_missing": (422, "Davet kodu geçersiz veya süresi dolmuş."),
        "idempotency_conflict": (409, "İşlem kimliği farklı bir istek için kullanılmış."),
    }
    status, detail = messages.get(exc.code, (409, "Sosyal kayıtlar tutarsız; işlem kaydedilmedi."))
    return HTTPException(status_code=status, detail=detail)


def _apply_postgres_social_workflow(method: str, player_id: str, *args, **kwargs) -> dict:
    with SOCIAL_LOCK:
        try:
            result = getattr(_postgres_social_runtime(), method)(player_id, *args, **kwargs)
        except SocialTransactionError as exc:
            raise _social_workflow_http_error(exc) from exc
        except PlatformServiceError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        for owner_id in result.get("affected_player_ids", []):
            player_data_store_service.load_player(owner_id)
        return {**result, "social": _social_view(player_id)}


def _apply_postgres_friend_operation(
    kind: str, player_id: str, target_id: str, request_id: str | None,
) -> dict:
    # Scope client IDs to the authenticated actor, not the operation/target:
    # changing either with the same ID must still conflict, not create a write.
    try:
        operation_id = social_operation_id(player_id, request_id)
    except SocialTransactionError as exc:
        raise _social_workflow_http_error(exc) from exc
    with SOCIAL_LOCK:
        try:
            with postgres_pool.joined_transaction():
                # Store transactions use this same lock order. Locking the
                # platform document after players would permit a deadlock.
                with platform_service._lock:
                    result = PostgresSocialTransactionRepository(postgres_pool).apply_friend_operation(
                        kind, player_id, target_id, operation_id,
                    )
                    blocks = {}
                    for owner_id in (player_id, target_id):
                        snapshot = player_data_repository.load(owner_id)
                        if snapshot is None:
                            raise SocialTransactionError("player_missing")
                        blocks[owner_id] = snapshot.profile.get("meta_progression_state", {}).get("blocked_player_ids", [])
                    platform_service.sync_social_blocks(blocks)
        except SocialTransactionError as exc:
            raise _social_workflow_http_error(exc) from exc
        # No live profile is mutated before commit. Reload committed revisions
        # so later ordinary profile saves cannot overwrite the social changes.
        for owner_id in (player_id, target_id):
            player_data_store_service.load_player(owner_id)
        return {**result, "social": _social_view(player_id)}


@app.post("/social/{player_id}/requests")
@persistent_operation
def send_friend_request(player_id: str, request: FriendRequestOperation) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    target_id = str(request.target_player_id).strip()
    if not target_id or target_id == player_id:
        raise HTTPException(status_code=422, detail="Geçerli bir oyuncu seç.")
    _require_social_open(player_id, target_id)
    if RUNTIME_STRICT:
        result = _apply_postgres_friend_operation("request", player_id, target_id, request.request_id)
        return {**result["social"], "replayed": result["replayed"]}
    with SOCIAL_LOCK:
        profile = _team_member_profile(player_id)
        target = _team_member_profile(target_id)
        if target_id in profile.blocked_player_ids or player_id in target.blocked_player_ids:
            raise HTTPException(status_code=422, detail="Bu oyuncuyla arkadaşlık isteği kullanılamıyor.")
        if target_id in profile.friend_ids:
            return {**_social_view(player_id), "replayed": True}
        if len(profile.friend_ids) >= 100 or len(target.friend_ids) >= 100:
            raise HTTPException(status_code=422, detail="Arkadaş sınırı 100 oyuncudur.")
        if player_id in target.outgoing_friend_request_ids:
            _replace_tuple(profile, "friend_ids", (*profile.friend_ids, target_id))
            _replace_tuple(target, "friend_ids", (*target.friend_ids, player_id))
            _replace_tuple(profile, "incoming_friend_request_ids", (value for value in profile.incoming_friend_request_ids if value != target_id))
            _replace_tuple(target, "outgoing_friend_request_ids", (value for value in target.outgoing_friend_request_ids if value != player_id))
        else:
            _replace_tuple(profile, "outgoing_friend_request_ids", (*profile.outgoing_friend_request_ids, target_id))
            _replace_tuple(target, "incoming_friend_request_ids", (*target.incoming_friend_request_ids, player_id))
        persist_player_data(player_id)
        persist_player_data(target_id)
    return _social_view(player_id)


@app.post("/social/{player_id}/requests/accept")
@persistent_operation
def accept_friend_request(player_id: str, request: FriendDecisionOperation) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    requester_id = str(request.requester_id).strip()
    _require_social_open(player_id, requester_id)
    if RUNTIME_STRICT:
        result = _apply_postgres_friend_operation("accept", player_id, requester_id, request.request_id)
        return {**result["social"], "replayed": result["replayed"]}
    with SOCIAL_LOCK:
        profile = _team_member_profile(player_id)
        requester = _team_member_profile(requester_id)
        if requester_id not in profile.incoming_friend_request_ids and requester_id not in profile.friend_ids:
            raise HTTPException(status_code=422, detail="Bekleyen arkadaşlık isteği bulunamadı.")
        if requester_id in profile.blocked_player_ids or player_id in requester.blocked_player_ids:
            raise HTTPException(status_code=422, detail="Bu oyuncuyla arkadaşlık isteği kullanılamıyor.")
        if requester_id not in profile.friend_ids and (len(profile.friend_ids) >= 100 or len(requester.friend_ids) >= 100):
            raise HTTPException(status_code=422, detail="Arkadaş sınırı 100 oyuncudur.")
        _replace_tuple(profile, "friend_ids", (*profile.friend_ids, requester_id))
        _replace_tuple(requester, "friend_ids", (*requester.friend_ids, player_id))
        _replace_tuple(profile, "incoming_friend_request_ids", (value for value in profile.incoming_friend_request_ids if value != requester_id))
        _replace_tuple(requester, "outgoing_friend_request_ids", (value for value in requester.outgoing_friend_request_ids if value != player_id))
        persist_player_data(player_id)
        persist_player_data(requester_id)
    return _social_view(player_id)


@app.post("/social/{player_id}/requests/reject")
@persistent_operation
def reject_friend_request(player_id: str, request: FriendDecisionOperation) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    requester_id = str(request.requester_id).strip()
    if RUNTIME_STRICT:
        result = _apply_postgres_friend_operation("reject", player_id, requester_id, request.request_id)
        return {**result["social"], "replayed": result["replayed"]}
    with SOCIAL_LOCK:
        profile = _team_member_profile(player_id)
        requester = _team_member_profile(requester_id)
        _replace_tuple(profile, "incoming_friend_request_ids", (value for value in profile.incoming_friend_request_ids if value != requester_id))
        _replace_tuple(requester, "outgoing_friend_request_ids", (value for value in requester.outgoing_friend_request_ids if value != player_id))
        persist_player_data(player_id)
        persist_player_data(requester_id)
    return _social_view(player_id)


@app.post("/social/{player_id}/requests/cancel")
@persistent_operation
def cancel_friend_request(player_id: str, request: FriendRequestCancelOperation) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    target_id = str(request.target_player_id).strip()
    if RUNTIME_STRICT:
        result = _apply_postgres_friend_operation("cancel", player_id, target_id, request.request_id)
        return {**result["social"], "replayed": result["replayed"]}
    with SOCIAL_LOCK:
        profile = _team_member_profile(player_id)
        target = _team_member_profile(target_id)
        _replace_tuple(profile, "outgoing_friend_request_ids", (value for value in profile.outgoing_friend_request_ids if value != target_id))
        _replace_tuple(target, "incoming_friend_request_ids", (value for value in target.incoming_friend_request_ids if value != player_id))
        persist_player_data(player_id)
        persist_player_data(target_id)
    return _social_view(player_id)


@app.post("/social/{player_id}/battle-invites/{invite_id}/decline")
@persistent_operation
def decline_social_battle_invite(
    player_id: str,
    invite_id: str,
    request: EventRegistrationOperation,
) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    if RUNTIME_STRICT:
        result = _apply_postgres_social_workflow("decide_battle_invite", player_id, invite_id, request.request_id, accept=False)
        return {**result["social"], "replayed": result["replayed"], "inbox": _reward_inbox_view(_team_member_profile(player_id))}
    with SOCIAL_LOCK:
        profile = _team_member_profile(player_id)
        invite = next((item for item in profile.social_battle_invites if item.get("invite_id") == invite_id), None)
        if invite is None or invite.get("opponent_id") != player_id:
            raise HTTPException(status_code=404, detail="Arkadaş savaşı daveti bulunamadı.")
        if invite.get("status") != "pending":
            raise HTTPException(status_code=422, detail="Bu davet artık beklemede değil.")
        challenger_id = str(invite["challenger_id"])
        for owner_id in (player_id, challenger_id):
            owner = _team_member_profile(owner_id)
            for item in owner.social_battle_invites:
                if item.get("invite_id") == invite_id:
                    item["status"] = "declined"
            persist_player_data(owner_id)
    return {**_social_view(player_id), "inbox": _reward_inbox_view(_team_member_profile(player_id))}


@app.post("/social/{player_id}/battle-invites")
@persistent_operation
def create_social_battle_invite(player_id: str, request: SocialBattleInviteOperation) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    opponent_id = str(request.opponent_id).strip()
    if RUNTIME_STRICT:
        result = _apply_postgres_social_workflow("create_battle_invite", player_id, opponent_id, request.request_id)
        return {**result["social"], "replayed": result["replayed"]}
    with SOCIAL_LOCK:
        profile = _team_member_profile(player_id)
        opponent = _team_member_profile(opponent_id)
        if opponent_id not in profile.friend_ids:
            raise HTTPException(status_code=422, detail="Arkadaş savaşı için önce arkadaş olmalısınız.")
        # Aynı arkadaşa bekleyen bir davet varken yenisi açılmaz.
        pending = next(
            (
                item for item in profile.social_battle_invites
                if item.get("status") == "pending"
                and item.get("challenger_id") == player_id
                and item.get("opponent_id") == opponent_id
            ),
            None,
        )
        if pending is not None:
            return {**_social_view(player_id), "replayed": True}
        invite_id = "friend-battle-" + hashlib.sha1(request.request_id.encode("utf-8")).hexdigest()[:16]
        existing = next((item for item in profile.social_battle_invites if item.get("invite_id") == invite_id), None)
        if existing is None:
            item = {
                "invite_id": invite_id,
                "challenger_id": player_id,
                "challenger_name": profile.display_name,
                "opponent_id": opponent_id,
                "opponent_name": opponent.display_name,
                "status": "pending",
                "match_type": "friend_battle",
                "ranked": False,
                "rewards_enabled": False,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            profile.social_battle_invites.append(dict(item))
            opponent.social_battle_invites.append(dict(item))
            profile.social_battle_invites[:] = profile.social_battle_invites[-50:]
            opponent.social_battle_invites[:] = opponent.social_battle_invites[-50:]
            persist_player_data(player_id)
            persist_player_data(opponent_id)
            platform_service.queue_notification(
                opponent_id,
                "Savaş daveti",
                f"{profile.display_name} seni kupasız savaşa çağırdı.",
                "gridshard://inbox",
                source_player_id=player_id,
            )
    return _social_view(player_id)


@app.post("/social/{player_id}/battle-invites/{invite_id}/accept")
@persistent_operation
def accept_social_battle_invite(
    player_id: str,
    invite_id: str,
    request: EventRegistrationOperation,
) -> dict:
    if request.player_id != player_id:
        raise HTTPException(status_code=403, detail="Başka bir oyuncu adına işlem yapılamaz.")
    if RUNTIME_STRICT:
        result = _apply_postgres_social_workflow("decide_battle_invite", player_id, invite_id, request.request_id, accept=True)
        invite = _postgres_social_runtime().invite(player_id, invite_id)
        if invite["status"] != "accepted" or invite.get("owner_boot_id") != RUNTIME_BOOT_ID:
            raise HTTPException(status_code=409, detail="Bu arkadaş savaşı artık açık değil.")
        battle = _create_unranked_social_session(invite["battle_session_id"], invite["challenger_id"], player_id, match_type="friend_battle")
        return {**result["social"], "replayed": result["replayed"], "battle": battle}
    with SOCIAL_LOCK:
        profile = _team_member_profile(player_id)
        invite = next((item for item in profile.social_battle_invites if item.get("invite_id") == invite_id), None)
        if invite is None or invite.get("opponent_id") != player_id:
            raise HTTPException(status_code=404, detail="Arkadaş savaşı daveti bulunamadı.")
        challenger_id = str(invite["challenger_id"])
        session_id = str(invite.get("battle_session_id") or f"social-{invite_id}")
        for owner_id in (player_id, challenger_id):
            owner = _team_member_profile(owner_id)
            for item in owner.social_battle_invites:
                if item.get("invite_id") == invite_id:
                    item["status"] = "accepted"
                    item["battle_session_id"] = session_id
            persist_player_data(owner_id)
    battle = _create_unranked_social_session(
        session_id,
        challenger_id,
        player_id,
        match_type="friend_battle",
    )
    return {**_social_view(player_id), "battle": battle}


def _team_summary(team: dict) -> dict:
    ratings = [max(0, int(_team_member_profile(member_id).rating)) for member_id in team.get("member_ids", [])]
    member_count = len(team.get("member_ids", []))
    member_limit = int(team.get("member_limit", 30))
    return {
        "team_id": team["team_id"],
        "name": team["name"],
        "member_count": member_count,
        "member_limit": member_limit,
        "total_trophies": sum(ratings),
        # Yalnız hazır açıklama gösterilir; eski serbest metin gösterilmez.
        "description_id": (
            str(team.get("description_id") or "")
            if team_description_text(team.get("description_id")) else ""
        ),
        "description": team_description_text(team.get("description_id")),
        "min_trophies": int(team.get("min_trophies", 0) or 0),
        "full": member_count >= member_limit,
        "appearance": team_appearance(team.get("cosmetics")),
    }


# Takım kurma bedeli (Devre Kredisi). Kurucu öder; başvuru ücretsizdir.
TEAM_CREATION_COST_CIRCUIT_CREDITS = 3000
TEAM_DIRECTORY_LIMIT = 100


def _team_lobby_view(player_id: str) -> dict:
    """Takımı olmayan oyuncunun gördüğü liste ve kurma koşulları."""
    listed_teams = team_service.list_teams()
    pending_team = next(
        (candidate for candidate in listed_teams if player_id in candidate.get("application_ids", [])),
        None,
    )
    directory = sorted(
        (_team_summary(candidate) for candidate in listed_teams),
        key=lambda item: (-item["total_trophies"], item["name"].casefold()),
    )[:TEAM_DIRECTORY_LIMIT]
    profile = _team_member_profile(player_id)
    return {
        "joined": False,
        "application_pending": pending_team is not None,
        "applied_team_id": pending_team.get("team_id") if pending_team else None,
        # Dolu takımlar da listelenir; başvuru düğmesi yalnız yeri olanda çıkar.
        "teams": directory,
        "available_teams": [item for item in directory if not item["full"]][:50],
        "creation": {
            "cost_circuit_credits": TEAM_CREATION_COST_CIRCUIT_CREDITS,
            "circuit_credits": max(0, int(profile.circuit_credits)),
            "min_trophy_options": list(TEAM_MIN_TROPHY_OPTIONS),
        },
        "viewer_trophies": max(0, int(profile.rating)),
        "request_policy": TEAM_REQUEST_POLICY,
    }


def _team_appearance_unlock_sources() -> dict[str, dict[str, int]]:
    """Görünüm seçeneği → onu doğrudan veren takım turnuvası sırası."""
    sources: dict[str, dict[str, int]] = {key: {} for key in TEAM_APPEARANCE_OPTIONS}
    for prize in TEAM_PRIZES:
        for reward_key, key in TEAM_PRIZE_APPEARANCE_KEYS.items():
            value = prize.get(reward_key)
            if value and value not in sources[key]:
                sources[key][value] = int(prize["position"])
    return sources


def _team_view(team: dict, player_id: str) -> dict:
    from .arena_canon import MODULES

    online_ids = set(player_profile_service._profiles)
    profiles = {
        member_id: _team_member_profile(member_id)
        for member_id in team.get("member_ids", [])
    }
    members = sorted(
        (
            {
                "player_id": member_id,
                "display_name": profile.display_name,
                "trophies": max(0, int(profile.rating)),
                "role": "owner" if member_id == team.get("owner_id") else "member",
                "online": member_id in online_ids or member_id == player_id,
            }
            for member_id, profile in profiles.items()
        ),
        key=lambda item: (-item["trophies"], item["display_name"].casefold()),
    )
    names = {
        member_id: profile.display_name
        for member_id, profile in profiles.items()
    }
    requests = []
    seen_request_weeks: set[tuple[str, str]] = set()
    for item in reversed(team.get("module_requests", [])[-100:]):
        requester_id = str(item.get("requester_id", ""))
        week_key = str(item.get("week_key", ""))
        requester_week = (requester_id, week_key)
        # Older builds allowed several requests from one player in the same
        # week.  Keep the newest one visible and collapse the legacy extras.
        if requester_id and week_key:
            if requester_week in seen_request_weeks:
                continue
            seen_request_weeks.add(requester_week)
        module = MODULES.get(str(item.get("module_id")), {})
        policy = TEAM_REQUEST_POLICY.get(str(item.get("rarity", "")), {})
        # Requests persisted before the current rarity amounts were lowered
        # must not keep advertising the legacy 12/8/4/2 target in the UI.
        # The service also applies this cap when the next donation mutates the
        # record, so the read model and write path stay consistent.
        requested_amount = int(item.get("requested_amount", policy.get("amount", 0)) or 0)
        if policy.get("amount"):
            requested_amount = min(requested_amount, int(policy["amount"]))
        donated_amount = min(int(item.get("donated_amount", 0) or 0), requested_amount)
        requests.append({
            **dict(item),
            "requested_amount": requested_amount,
            "donated_amount": donated_amount,
            "fulfilled": bool(item.get("fulfilled")) or donated_amount >= requested_amount,
            "module_name_tr": module.get("name_tr", item.get("module_id", "Modül")),
            "requester_name": names.get(item.get("requester_id"), "Oyuncu"),
            "is_own": item.get("requester_id") == player_id,
        })
    # Yalnız hazır mesajlar gösterilir; eski serbest metinler gösterilmez.
    messages = [
        {
            **visible,
            "author_name": names.get(item.get("author_id"), "Oyuncu"),
            "is_own": item.get("author_id") == player_id,
        }
        for item in team.get("messages", [])[-100:]
        if item.get("visibility", "visible") == "visible"
        and (visible := visible_message(item)) is not None
    ]
    challenges = []
    completed_session_ids: set[str] = set()
    for stored in reversed(team.get("training_challenges", [])[-50:]):
        item = dict(stored)
        if item.get("status") == "accepted" and _battle_session_finished(item.get("battle_session_id")):
            item["status"] = "completed"
            completed_session_ids.add(str(item.get("battle_session_id") or ""))
        challenges.append({
            **item,
            "challenger_name": names.get(item.get("challenger_id"), "Oyuncu"),
            "opponent_name": names.get(item.get("opponent_id"), "Oyuncu"),
            "can_accept": (
                item.get("opponent_id") == player_id
                and item.get("status") == "pending"
            ),
        })
    # Read-time reconciliation also persists the terminal state. This covers
    # battles completed by an older runner process before the authoritative
    # finish callback learned how to close team invitations.
    for session_id in completed_session_ids:
        if session_id:
            team_service.complete_training_challenge(session_id)
    applicants = []
    for applicant_id in team.get("application_ids", []):
        try:
            applicant = _team_member_profile(str(applicant_id))
        except Exception:
            continue
        applicants.append({
            "player_id": applicant.player_id,
            "display_name": applicant.display_name,
            "trophies": max(0, int(applicant.rating)),
            "rank_name_tr": applicant.league_name_tr,
        })
    overview = _public_team_profile_view(team["team_id"])
    # Ebeveyn ayarı kapalıysa takım sohbeti bu oyuncuya gösterilmez.
    social_closed = platform_service.social_closed(player_id)
    return {
        "joined": True,
        "social_closed": social_closed,
        **_team_summary(team),
        "average_trophies": overview["average_trophies"],
        "statistics": overview["statistics"],
        "tournament": overview["tournament"],
        "owner_id": team.get("owner_id"),
        "is_owner": team.get("owner_id") == player_id,
        "cosmetics": dict(team.get("cosmetics") or {}),
        "appearance": team_appearance(team.get("cosmetics")),
        "appearance_options": {
            key: list(values) for key, values in TEAM_APPEARANCE_OPTIONS.items()
        },
        "appearance_unlocked": team_appearance_unlocked(team.get("cosmetics")),
        "appearance_unlock_sources": _team_appearance_unlock_sources(),
        "applications": applicants,
        "pending_application_count": len(applicants) if team.get("owner_id") == player_id else 0,
        "members": members,
        "module_requests": requests,
        "module_request_available": team_service.module_request_available(team, player_id),
        "messages": [] if social_closed else messages,
        "training_challenges": challenges,
        "request_policy": TEAM_REQUEST_POLICY,
        "online_opponents": [
            item for item in members
            if item["player_id"] != player_id and item["online"]
        ],
    }


@app.get("/teams")
@persistent_operation
def list_teams() -> dict:
    return {
        "teams": [_team_summary(team) for team in team_service.list_teams()]
    }


@app.get("/teams/player/{player_id}")
@persistent_operation
def get_player_team(player_id: str) -> dict:
    team = team_service.team_for_player(player_id)
    profile = _team_member_profile(player_id)
    membership = (team["team_id"], team["name"]) if team else (None, None)
    if (profile.team_id, profile.team_name) != membership:
        profile.team_id, profile.team_name = membership
        persist_player_data(player_id)
    if team is None:
        return _team_lobby_view(player_id)
    return _team_view(team, player_id)


def _sync_team_membership(player_id: str) -> None:
    # A receipt is historical evidence, not a current membership snapshot.
    # Replaying an old acceptance/removal must not undo a later leave/join.
    team = team_service.team_for_player(player_id)
    profile = _team_member_profile(player_id)
    membership = (team["team_id"], team["name"]) if team else (None, None)
    if (profile.team_id, profile.team_name) != membership:
        profile.team_id, profile.team_name = membership
        persist_player_data(player_id)


def _current_team_operation_view(team_id: str, player_id: str) -> dict:
    try:
        team = team_service.get_team(team_id)
    except TeamServiceError:
        return get_player_team(player_id)
    return _team_view(team, player_id)


@app.post("/teams")
@persistent_operation
def create_team(request: TeamCreateRequest) -> dict:
    profile = _team_member_profile(request.player_id)
    cost = TEAM_CREATION_COST_CIRCUIT_CREDITS
    # Yinelenen istek makbuzdan yanıtlanır; bedel yeniden sorulmaz (kurucu o
    # arada takımdan ayrılmış olsa da). Takımdaki oyuncuyu hizmet reddeder.
    if (
        profile.circuit_credits < cost
        and team_service.team_for_player(request.player_id) is None
        and not team_service.has_receipt(request.request_id)
    ):
        raise HTTPException(
            status_code=422,
            detail=f"Takım kurmak için {cost} Devre Kredisi gerekli.",
        )
    try:
        result = team_service.create_team(
            request.player_id,
            request.name,
            request.request_id,
            description=request.description,
            description_id=request.description_id,
            min_trophies=request.min_trophies,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not result["replayed"] and cost > 0:
        profile.circuit_credits -= cost
        persist_player_data(request.player_id)
    _sync_team_membership(request.player_id)
    return {**_current_team_operation_view(result["team_id"], request.player_id), "replayed": result["replayed"]}


@app.post("/teams/{team_id}/join")
@persistent_operation
def join_team(team_id: str, request: TeamJoinRequest) -> dict:
    profile = _team_member_profile(request.player_id)
    try:
        result = team_service.join_team(
            request.player_id,
            team_id,
            request.request_id,
            trophies=max(0, int(profile.rating)),
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        **_team_lobby_view(request.player_id),
        "application_pending": True,
        "applied_team_id": result["team_id"],
        "replayed": result["replayed"],
    }


@app.post("/teams/{team_id}/applications/withdraw")
@persistent_operation
def withdraw_team_application(team_id: str, request: TeamJoinRequest) -> dict:
    try:
        result = team_service.withdraw_application(
            request.player_id,
            team_id,
            request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {**_team_lobby_view(request.player_id), "replayed": result["replayed"]}


@app.post("/teams/{team_id}/applications/review")
@persistent_operation
def review_team_application(team_id: str, request: TeamApplicationActionRequest) -> dict:
    try:
        result = team_service.review_application(
            team_id=team_id,
            owner_id=request.player_id,
            applicant_id=request.applicant_id,
            accept=request.accept,
            request_id=request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _sync_team_membership(request.applicant_id)
    return {**_current_team_operation_view(team_id, request.player_id), "replayed": result["replayed"]}


@app.post("/teams/{team_id}/members/remove")
@persistent_operation
def remove_team_member(team_id: str, request: TeamMemberActionRequest) -> dict:
    try:
        result = team_service.remove_member(
            team_id=team_id,
            owner_id=request.player_id,
            member_id=request.member_id,
            request_id=request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _sync_team_membership(request.member_id)
    return {**_current_team_operation_view(team_id, request.player_id), "replayed": result["replayed"]}


@app.post("/teams/{team_id}/leave")
@persistent_operation
def leave_team(team_id: str, request: TeamActionRequest) -> dict:
    try:
        result = team_service.leave_team(
            team_id=team_id,
            player_id=request.player_id,
            request_id=request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _sync_team_membership(request.player_id)
    return {**_team_lobby_view(request.player_id), "replayed": result["replayed"]}


@app.post("/teams/{team_id}/owner/transfer")
@persistent_operation
def transfer_team_owner(team_id: str, request: TeamMemberActionRequest) -> dict:
    try:
        result = team_service.transfer_ownership(
            team_id=team_id,
            owner_id=request.player_id,
            member_id=request.member_id,
            request_id=request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {**_current_team_operation_view(team_id, request.player_id), "replayed": result["replayed"]}


@app.post("/teams/{team_id}/cosmetics")
@persistent_operation
def update_team_cosmetics(team_id: str, request: TeamCosmeticsRequest) -> dict:
    try:
        result = team_service.set_cosmetics(
            team_id=team_id,
            owner_id=request.player_id,
            selections={
                "emblem_id": request.emblem_id,
                "frame_id": request.frame_id,
                "name_color_id": request.name_color_id,
            },
            request_id=request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not result["replayed"]:
        defer_measurement(request.player_id,'cosmetic_equipped',{'scope':'team'},identity=request.request_id)
    return {**_current_team_operation_view(team_id, request.player_id), "replayed": result["replayed"]}


@app.post("/teams/{team_id}/module-requests")
@persistent_operation
def create_team_module_request(team_id: str, request: TeamModuleRequest) -> dict:
    from .arena_canon import MODULES, unlocked_module_ids

    profile = _team_member_profile(request.player_id)
    module = MODULES.get(request.module_id)
    if module is None or request.module_id not in unlocked_module_ids(
        max(profile.rating, profile.highest_rating), profile.legacy_module_unlocks
    ):
        raise HTTPException(
            status_code=422,
            detail="Yalnız koleksiyonda açılmış modüller istenebilir.",
        )
    try:
        result = team_service.create_module_request(
            team_id=team_id,
            player_id=request.player_id,
            module_id=request.module_id,
            rarity=str(module["rarity"]),
            request_id=request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        **_team_view(team_service.get_team(team_id), request.player_id),
        "operation": result,
    }


TEAM_DONATION_LOCK = Lock()


@contextmanager
def _team_donation_transaction(team_id: str, donor_id: str, module_request_id: str):
    """Serialize a team request and both player shard balances in production."""
    with TEAM_DONATION_LOCK:
        involved = [donor_id]
        try:
            if RUNTIME_STRICT:
                with postgres_pool.joined_transaction() as connection:
                    connection.execute(
                        "SELECT singleton FROM team_document WHERE singleton = TRUE FOR UPDATE"
                    )
                    team = team_service.get_team(team_id)
                    target = next(
                        (item for item in team.get("module_requests", [])
                         if item.get("request_id") == module_request_id), None,
                    )
                    if target is None:
                        raise HTTPException(status_code=404, detail="Modül isteği bulunamadı.")
                    involved.append(str(target["requester_id"]))
                    connection.execute(
                        "SELECT player_id FROM player_data WHERE player_id = ANY(%s) "
                        "ORDER BY player_id FOR UPDATE",
                        (sorted(set(involved)),),
                    )
                    for player_id in set(involved):
                        if player_data_repository.load(player_id) is not None:
                            player_data_store_service.load_player(player_id)
                    yield target
            else:
                team = team_service.get_team(team_id)
                target = next(
                    (item for item in team.get("module_requests", [])
                     if item.get("request_id") == module_request_id), None,
                )
                if target is None:
                    raise HTTPException(status_code=404, detail="Modül isteği bulunamadı.")
                yield target
        except BaseException:
            if RUNTIME_STRICT:
                for player_id in set(involved):
                    if player_data_repository.load(player_id) is not None:
                        player_data_store_service.load_player(player_id)
                    else:
                        player_profile_service._profiles.pop(player_id, None)
            raise


@app.post("/teams/{team_id}/module-requests/{module_request_id}/donate")
@persistent_operation
def donate_team_module_shard(
    team_id: str,
    module_request_id: str,
    request: TeamActionRequest,
) -> dict:
    try:
        with _team_donation_transaction(team_id, request.player_id, module_request_id) as target:
            donor = _team_member_profile(request.player_id)
            module_id = str(target.get("module_id", ""))
            result = team_service.donate_module_shard(
                team_id=team_id,
                player_id=request.player_id,
                module_request_id=module_request_id,
                request_id=request.request_id,
                available_amount=int(donor.module_shards.get(module_id, 0)),
            )
            if not result["replayed"]:
                requester = _team_member_profile(result["requester_id"])
                donor.module_shards[module_id] = int(donor.module_shards.get(module_id, 0)) - 1
                requester.module_shards[module_id] = int(requester.module_shards.get(module_id, 0)) + 1
                persist_player_data(donor.player_id)
                persist_player_data(requester.player_id)
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except PlayerDataStoreError as exc:
        raise HTTPException(status_code=503, detail="Takım bağışı kaydedilemedi; yeniden dene.") from exc
    return {
        **_team_view(team_service.get_team(team_id), request.player_id),
        "operation": result,
    }


@app.post("/teams/{team_id}/messages")
@persistent_operation
def post_team_message(team_id: str, request: TeamMessageRequest) -> dict:
    _require_social_open(request.player_id)
    try:
        result = team_service.post_message(
            team_id=team_id,
            player_id=request.player_id,
            preset_id=request.preset_id,
            request_id=request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        **_team_view(team_service.get_team(team_id), request.player_id),
        "operation": result,
    }


@app.post("/teams/{team_id}/training-challenges")
@persistent_operation
def create_team_training_challenge(
    team_id: str,
    request: TeamTrainingChallengeRequest,
) -> dict:
    if request.opponent_id not in player_profile_service._profiles:
        raise HTTPException(status_code=422, detail="Seçilen takım üyesi çevrimiçi değil.")
    try:
        result = team_service.create_training_challenge(
            team_id=team_id,
            player_id=request.player_id,
            opponent_id=request.opponent_id,
            request_id=request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        **_team_view(team_service.get_team(team_id), request.player_id),
        "operation": result,
    }


@app.post("/teams/{team_id}/training-challenges/{challenge_id}/accept")
@persistent_operation
def accept_team_training_challenge(
    team_id: str,
    challenge_id: str,
    request: TeamActionRequest,
) -> dict:
    try:
        result = team_service.accept_training_challenge(
            team_id=team_id,
            player_id=request.player_id,
            challenge_id=challenge_id,
            request_id=request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    challenge = result["challenge"]
    battle = _create_unranked_social_session(
        str(challenge["battle_session_id"]),
        str(challenge["challenger_id"]),
        str(challenge["opponent_id"]),
        match_type="team_training",
    )
    return {
        **_team_view(team_service.get_team(team_id), request.player_id),
        "operation": {**result, "battle": battle},
    }


@app.post("/teams/{team_id}/training-challenges/{challenge_id}/decline")
@persistent_operation
def decline_team_training_challenge(
    team_id: str,
    challenge_id: str,
    request: TeamActionRequest,
) -> dict:
    try:
        result = team_service.decline_training_challenge(
            team_id=team_id,
            player_id=request.player_id,
            challenge_id=challenge_id,
            request_id=request.request_id,
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        **_team_view(team_service.get_team(team_id), request.player_id),
        "operation": result,
        "inbox": _reward_inbox_view(_team_member_profile(request.player_id)),
    }


@app.post("/participants/{player_id}/bootstrap")
def bootstrap_test_participant(
    player_id: str,
) -> dict:
    player_already_loaded = (
        player_id
        in player_profile_service._profiles
        or player_id
        in player_statistics_service._statistics
        or player_id
        in player_settings_service._settings
    )

    stored_snapshot = None

    if not player_already_loaded:
        stored_snapshot = (
            player_data_repository
            .load(player_id)
        )

        if stored_snapshot is not None:
            (
                player_data_store_service
                .load_player(
                    player_id
                )
            )

    profile = (
        player_profile_service
        .get_or_create(
            player_id
        )
    )
    statistics = (
        player_statistics_service
        .get_or_create(
            player_id
        )
    )
    # Older saved profiles kept verified results only in the statistics
    # snapshot. Promote those totals once so trophy + win based operator titles
    # remain correct after upgrading an existing account.
    for result_key in ("wins", "losses", "draws"):
        profile.lifetime_stats[result_key] = max(
            int(profile.lifetime_stats.get(result_key, 0)),
            int(getattr(statistics, result_key, 0)),
        )
    settings = (
        player_settings_service
        .get_or_create(
            player_id
        )
    )

    # Restoring an existing account can apply the four-week season rollover,
    # so the normalized state must also be persisted.
    persist_player_data(
        player_id
    )

    return {
        "player_id": player_id,
        "identity": {
            "kind":
                "participant",
            "player_id":
                player_id,
        },
        "profile": profile.to_view(),
        "statistics":
            statistics.to_view(),
        "settings":
            settings.to_view(),
    }


@app.get("/profile/{player_id}")
@persistent_operation
def get_profile(
    player_id: str,
) -> dict:
    profile = player_profile_service.get_or_create(
        player_id
    )
    if not RUNTIME_STRICT:
        persist_player_data(player_id)  # Production UOW already saves normalized read models.
    return profile.to_view()


@app.get("/profile/{player_id}/meta-progression")
@persistent_operation
def get_player_meta_progression(player_id: str) -> dict:
    from .competition_control import followup_season_active

    profile = player_profile_service.get_or_create(player_id)
    return {
        **meta_progression_service.view(profile),
        "followup_season_active": followup_season_active(),
        "expedition_music_available": introduced(pve_expedition.MATCH_TYPE, player_profile_service.now()),
        "copper_dawn_music_available": False,
    }


@app.middleware('http')
async def shop_private_cache_policy(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith('/profile/') and '/shop-offers' in request.url.path:
        response.headers['Cache-Control'] = 'no-store'
    return response


@app.exception_handler(shop_offers.ShopOfferError)
async def shop_offer_error_response(request: Request, exc):
    codes = {'offer_not_found':404, 'offer_revision_stale':409, 'offer_preview_stale':409,
        'purchase_limit_reached':409, 'purchase_request_conflict':409, 'offer_expired':409,
        'offer_not_started':409, 'offer_rollout_closed':409, 'offer_unpublished':404,
        'arena_locked':403, 'account_ineligible':403, 'purchase_request_invalid':422,
        'insufficient_funds':422, 'already_owned':409}
    english = {'already_owned':'You already own at least one item in this set. No credits were spent.',
        'insufficient_funds':'Not enough Circuit Credits.',
        'purchase_limit_reached':'Both purchases for this UTC week have been used.',
        'purchase_request_conflict':'This request ID belongs to another purchase.',
        'offer_preview_stale':'The offer changed. Review it again.',
        'offer_revision_stale':'This offer revision is unavailable. Refresh the shop.',
        'offer_expired':'This offer has expired.', 'offer_not_started':'This offer has not started.',
        'offer_rollout_closed':'This offer is not enabled for this server release.',
        'arena_locked':'The required arena has not been unlocked.',
        'account_ineligible':'This account is not eligible for the offer.'}
    return JSONResponse(status_code=codes.get(exc.code,503), content=dict(code=exc.code,
        detail=str(exc), message_en=english.get(exc.code,'The shop action could not be completed. Refresh and try again.')),
        headers={'Cache-Control':'no-store'})


def _shop_profile(player_id):
    # JSON development also reloads a committed receipt after a lost response.
    # Production has already loaded and locked the account in its outer UOW.
    if not RUNTIME_STRICT and player_data_repository.load(player_id) is not None:
        player_data_store_service.load_player(player_id)
    return _team_member_profile(player_id)


def _shop_quote(profile, catalog, identity, revision):
    previous = deepcopy(profile.shop_offer_state)
    result = shop_transactions.quote(profile,catalog,identity,revision,
        moment=player_profile_service.now(),secret=participant_auth_service.signing_key)
    if profile.shop_offer_state != previous:
        persist_player_data(profile.player_id)
    return result


@app.get('/profile/{player_id}/shop-offers')
@persistent_operation
def get_player_shop_offers(player_id: str) -> dict:
    profile = _shop_profile(player_id)
    catalog = shop_offers.load_catalog()
    result = []
    for row in catalog.document['offers']:
        if row['status'] != 'published':
            continue
        try:
            catalog.offer(row['id'],row['revision'],moment=player_profile_service.now())
            result.append(_shop_quote(profile,catalog,row['id'],row['revision']))
        except shop_offers.ShopOfferError as exc:
            if exc.code in {'offer_not_started','offer_expired','offer_rollout_closed'}:
                continue
            if exc.code == 'arena_locked':
                result.append(dict(offer={k:row[k] for k in ('id','revision','title_tr','title_en','minimum_arena','price','limit','art',*(['kind'] if 'kind' in row else []))},
                                   can_purchase=False,blocking_code=exc.code))
            else:
                raise
    return dict(protocol='shop-offers-v1',availability='open' if result else 'closed',offers=result)


@app.get('/profile/{player_id}/shop-offers/{offer_id}')
@persistent_operation
def get_player_shop_offer(player_id: str, offer_id: str, revision: int = Query(ge=1)) -> dict:
    return dict(protocol='shop-offers-v1',**_shop_quote(_shop_profile(player_id),shop_offers.load_catalog(),offer_id,revision))


@app.post('/profile/{player_id}/shop-offers/{offer_id}/purchase')
@persistent_operation
def purchase_player_shop_offer(player_id: str, offer_id: str, request: ShopOfferPurchaseRequest) -> dict:
    profile = _shop_profile(player_id)
    receipt = shop_transactions.purchase(profile,shop_offers.load_catalog,offer_id,request.revision,request.preview_hash,
        request_id=request.request_id,moment=player_profile_service.now(),secret=participant_auth_service.signing_key,
        persist=lambda:persist_player_data(player_id))
    defer_measurement(player_id,'reward_delivered',{'source':'shop'},identity=f"offer:{receipt['purchase_id']}")
    return dict(profile=profile.to_view(),meta_progression=meta_progression_service.view(profile),shop_purchase_receipt=receipt)


def _daily_challenge_profile(player_id):
    if RUNTIME_STRICT or os.environ.get('GRIDSHARD_DAILY_CHALLENGE_LOCAL') != '1':
        raise HTTPException(status_code=404, detail='Günlük Devre Deneyi henüz açık değil.')
    return _team_member_profile(player_id)


def _s3_activity_enabled():
    if not RUNTIME_STRICT:
        return os.environ.get('GRIDSHARD_S3_ACTIVITY_LOCAL') == '1'
    return introduced(random_deck_event.MATCH_TYPE, player_profile_service.now())


@app.get('/profile/{player_id}/s3-activities')
@persistent_operation
def get_s3_activities(player_id: str) -> dict:
    if not _s3_activity_enabled():
        raise HTTPException(status_code=404, detail='Sezon 3 etkinlikleri henüz açık değil.')
    moment = player_profile_service.now().astimezone(timezone.utc)
    event = (random_deck_event.status(_team_member_profile(player_id), moment)
             if random_deck_event.available(moment, scheduled=RUNTIME_STRICT) else None)
    return {'random_deck': event}


def _expedition_uses_calendar():
    return RUNTIME_STRICT or any(period['season_number'] == pve_expedition.PROTECTION_SEASON
                                 for period in load_calendar().periods.values())


def _expedition_profile(player_id):
    moment = player_profile_service.now().astimezone(timezone.utc)
    if not RUNTIME_STRICT and os.environ.get('GRIDSHARD_EXPEDITION_LOCAL') != '1':
        raise HTTPException(status_code=404, detail='Devre Seferi henüz açık değil.')
    profile = _team_member_profile(player_id)
    if (not pve_expedition.scheduled_window(moment, scheduled=_expedition_uses_calendar())
            and not profile.pve_expedition_state.get('run')):
        raise HTTPException(status_code=404, detail='Devre Seferi şu anda açık değil.')
    return profile, moment


def _expedition_can_start(moment):
    return pve_expedition.available(moment, scheduled=_expedition_uses_calendar())


def _expedition_view(state, moment):
    can_start = _expedition_can_start(moment)
    period = pve_expedition.route_reward_period(moment, scheduled=_expedition_uses_calendar()) if can_start else None
    return {**state, 'can_start': can_start, 'reward_season': period['season_number'] if period else None,
            'season_run_available': pve_expedition.can_switch_to_reward_period(state['run'], period)}


@app.get('/profile/{player_id}/expedition')
@persistent_operation
def get_expedition(player_id: str) -> dict:
    profile, moment = _expedition_profile(player_id)
    period = pve_expedition.route_reward_period(moment, scheduled=_expedition_uses_calendar())
    return _expedition_view(pve_expedition.view(profile, upcoming_period=period), moment)


@app.post('/profile/{player_id}/expedition')
@persistent_operation
def start_expedition(player_id: str, request: ExpeditionStartRequest) -> dict:
    profile, moment = _expedition_profile(player_id)
    can_start = _expedition_can_start(moment)
    current = profile.pve_expedition_state.get('run')
    if not can_start and (not current or current['id'] == request.restart_from):
        raise HTTPException(status_code=409, detail='Devre Seferi yeni koşulara kapalı.')
    try:
        result = pve_expedition.start(profile, now=moment, restart_from=request.restart_from,
                                      scheduled=_expedition_uses_calendar(),
                                      persist=lambda: persist_player_data(player_id))
    except pve_expedition.ExpeditionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _expedition_view(result, moment)


@app.post('/profile/{player_id}/expedition/{run_id}/route')
@persistent_operation
def choose_expedition_route(player_id: str, run_id: str, request: ExpeditionRouteRequest) -> dict:
    profile, moment = _expedition_profile(player_id)
    try:
        result = pve_expedition.choose_route(profile, run_id, request.route,
                                             persist=lambda: persist_player_data(player_id))
    except pve_expedition.ExpeditionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _expedition_view(result, moment)


@app.post('/profile/{player_id}/expedition/rewards/{node_id}')
@persistent_operation
def claim_expedition_reward(player_id: str, node_id: str, request: ExpeditionRewardRequest) -> dict:
    profile = _team_member_profile(player_id)
    moment = player_profile_service.now()
    try:
        receipt = pve_expedition.claim_reward(profile, node_id, request.option_id, now=moment,
                                              persist=lambda: persist_player_data(player_id))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {**_expedition_view(pve_expedition.view(profile), moment), 'receipt': receipt}


@app.get('/profile/{player_id}/daily-challenge')
@persistent_operation
def get_daily_challenge(player_id: str) -> dict:
    return daily_challenge.view(_daily_challenge_profile(player_id), now=player_profile_service.now())


@app.get('/profile/{player_id}/current-storm')
@persistent_operation
def get_current_storm(player_id: str, preview: bool = False) -> dict:
    return {"event": current_storm_event.status(_team_member_profile(player_id), player_profile_service.now(),
                                                preview=preview and _current_storm_preview_enabled())}


@app.post('/profile/{player_id}/current-storm/rewards/{day}')
@persistent_operation
def claim_current_storm(player_id: str, day: str, request: CurrentStormRewardRequest) -> dict:
    profile = _team_member_profile(player_id)
    try:
        receipt = current_storm_event.claim(profile, day, request.option_id, player_profile_service.now(),
                                            lambda: persist_player_data(player_id))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"receipt": receipt}


@app.get('/profile/{player_id}/mirror-circuit')
@persistent_operation
def get_mirror_circuit(player_id: str, preview: bool = False) -> dict:
    return {'event': mirror_circuit_event.status(_team_member_profile(player_id), player_profile_service.now(),
                                                preview=preview and _mirror_circuit_preview_enabled())}


@app.post('/profile/{player_id}/mirror-circuit/rewards/{period}')
@persistent_operation
def claim_mirror_circuit(player_id: str, period: str, request: CurrentStormRewardRequest) -> dict:
    profile = _team_member_profile(player_id)
    try:
        receipt = mirror_circuit_event.claim(profile, period, request.option_id, player_profile_service.now(),
                                             lambda: persist_player_data(player_id))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {'receipt': receipt}


@app.get('/profile/{player_id}/s5-progress')
@persistent_operation
def get_s5_progress(player_id: str) -> dict:
    profile = _team_member_profile(player_id)
    now = player_profile_service.now()
    return {"team_goal": team_shared_goal.view(team_service, profile, now), "mastery": mastery_progress.view(profile, now)}


@app.post('/profile/{player_id}/s5-progress/team-goal/{period}')
@persistent_operation
def claim_team_goal(player_id: str, period: str) -> dict:
    profile = _team_member_profile(player_id)
    try:
        result = team_shared_goal.claim(team_service, profile, period, player_profile_service.now(),
                                        lambda: persist_player_data(player_id))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"receipt": result}


@app.post('/profile/{player_id}/s5-progress/mastery')
@persistent_operation
def claim_repair_mastery(player_id: str) -> dict:
    profile = _team_member_profile(player_id)
    try:
        result = mastery_progress.claim(profile, player_profile_service.now(), lambda: persist_player_data(player_id))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"receipt": result}


@app.post('/profile/{player_id}/daily-challenge/start')
@persistent_operation
def start_daily_challenge(player_id: str) -> dict:
    profile = _daily_challenge_profile(player_id)
    try:
        run = daily_challenge.start(profile, now=player_profile_service.now(),
                                    persist=lambda: persist_player_data(player_id))
        _measure_challenge(player_id, run, 'started')
        return run
    except daily_challenge.ChallengeError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@app.post('/profile/{player_id}/daily-challenge/{run_id}/resolve')
@persistent_operation
def resolve_daily_challenge(player_id: str, run_id: str, request: DailyChallengeOpeningRequest) -> dict:
    profile = _daily_challenge_profile(player_id)
    try:
        run = daily_challenge.resolve(profile, run_id, request.definition_id, now=player_profile_service.now(),
                                      persist=lambda: persist_player_data(player_id))
        if not run.get('replayed'):
            stage = ('first_success' if run.get('first_success') else 'replay') if run['status'] == 'solved' else 'failed'
            _measure_challenge(player_id, run, stage)
        return run
    except daily_challenge.ChallengeError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@app.post('/profile/{player_id}/daily-challenge/{run_id}/cancel')
@persistent_operation
def cancel_daily_challenge(player_id: str, run_id: str) -> dict:
    profile = _daily_challenge_profile(player_id)
    try:
        run = daily_challenge.cancel(profile, run_id, now=player_profile_service.now(),
                                     persist=lambda: persist_player_data(player_id))
        if run['status'] == 'cancelled':
            _measure_challenge(player_id, run, 'cancelled')
        return run
    except daily_challenge.ChallengeError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


def _measure_challenge(player_id, run, stage):
    elapsed = run.get('result', {}).get('at_ms')
    duration = 'none' if elapsed is None else '0_3s' if elapsed < 3000 else '3_8s' if elapsed < 8000 else '8s_plus'
    defer_measurement(player_id, 'daily_challenge', {'problem':run['problem_id'], 'stage':stage, 'duration':duration},
                      identity=f"challenge:{run['id']}:{stage}")


@app.get('/profile/{player_id}/reward-choices')
@persistent_operation
def get_player_reward_choices(player_id: str,limit: int=20,after: str | None=None) -> dict:
    profile=_team_member_profile(player_id)
    try:
        return reward_choices.view(profile,moment=player_profile_service.now(),limit=limit,after=after,repository=_choice_repository())
    except (reward_choices.RewardChoiceError,RewardEntitlementError,RewardDefinitionError) as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@app.get('/profile/{player_id}/reward-choices/{entitlement_id}')
@persistent_operation
def get_player_reward_choice(player_id: str,entitlement_id: str) -> dict:
    profile=_team_member_profile(player_id)
    try:item=reward_choices.get(profile,entitlement_id,repository=_choice_repository())
    except (reward_choices.RewardChoiceError,RewardEntitlementError,RewardDefinitionError) as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
    if item is None:raise HTTPException(status_code=404,detail='Bu hesaba ait seçim hakkı bulunamadı.')
    return dict(reward_choice=reward_choices.public(item),reward_choice_receipt=item['receipt'])


@app.post('/profile/{player_id}/reward-choices/{entitlement_id}/claim')
@persistent_operation
def claim_player_reward_choice(player_id: str,entitlement_id: str,request: RewardChoiceClaimRequest) -> dict:
    profile=_team_member_profile(player_id)
    try:
        repository=_choice_repository()
        if reward_choices.get(profile,entitlement_id,repository=repository) is None:
            raise HTTPException(status_code=404,detail='Bu hesaba ait seçim hakkı bulunamadı.')
        receipt=reward_choices.claim(profile,entitlement_id,request.option_id,request_id=request.request_id,
            moment=player_profile_service.now(),repository=repository,
            persist=(lambda:persist_player_data(player_id)) if RUNTIME_STRICT else None)
        if not RUNTIME_STRICT:persist_player_data(player_id)
        defer_measurement(player_id,'reward_delivered',{'source':'choice'},identity=f'choice:{entitlement_id}')
        return dict(profile=profile.to_view(),reward_choice_receipt=receipt)
    except (reward_choices.RewardChoiceError,RewardEntitlementError,RewardDefinitionError) as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@app.post("/profile/{player_id}/meta-progression/arena/{node_id}/claim")
@persistent_operation
def claim_player_arena_reward(player_id: str, node_id: str, request: MetaOperationRequest) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.claim_arena_reward(profile, node_id)
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return {"receipt": receipt, "meta_progression": meta_progression_service.view(profile), "profile": profile.to_view()}


@app.post("/profile/{player_id}/operator-titles/{title_id}/claim")
@persistent_operation
def claim_player_operator_title_reward(player_id: str, title_id: str, request: MetaOperationRequest) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.claim_operator_title_reward(profile, title_id)
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return {"receipt": receipt, "meta_progression": meta_progression_service.view(profile), "profile": profile.to_view()}


@app.post(
    "/profile/{player_id}/meta-progression/modules/{module_definition_id}/upgrade"
)
@persistent_operation
def upgrade_player_collection_module(
    player_id: str,
    module_definition_id: str,
    request: MetaOperationRequest,
) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.upgrade_module(
            profile,
            module_definition_id,
            request.request_id,
        )
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return {
        "receipt": receipt,
        "meta_progression": meta_progression_service.view(profile),
        "profile": profile.to_view(),
    }


@app.post(
    "/profile/{player_id}/meta-progression/chests/gifts/{definition_id}/claim"
)
@persistent_operation
def claim_player_progression_gift_chest(
    player_id: str,
    definition_id: str,
    request: MetaOperationRequest,
) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.claim_and_open_gift_chest(
            profile,
            definition_id,
            request.request_id,
        )
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return {
        "receipt": receipt,
        "meta_progression": meta_progression_service.view(profile),
        "profile": profile.to_view(),
    }


def chest_economy_operation(function):
    @wraps(function)
    def guarded(player_id: str, *args, **kwargs):
        # Collection/opening shares the same row lock and transaction as the
        # refund worker, including when a deferred chest belongs to an old season.
        with _store_economy_transaction(player_id):
            return function(player_id, *args, **kwargs)
    return guarded


def _complete_chest_team_rewards(receipt: dict) -> None:
    for item in receipt.get("receipts", [receipt]):
        team = item.get("team_reward")
        if team:
            # A collected crate can outlive its original team. Its personal
            # contents must remain claimable; never award cosmetics to a new team.
            try:
                team_service.get_team(str(team["team_id"]))
            except TeamServiceError:
                item["team_unlocks"] = {}
                continue
            item["team_unlocks"] = team_service.grant_reward_cosmetics(
                str(team["team_id"]), item["rewards"], grant_id=team["grant_id"],
            )


@app.post(
    "/profile/{player_id}/meta-progression/chests/{chest_id}/open"
)
@persistent_operation
@chest_economy_operation
def open_player_progression_chest(
    player_id: str,
    chest_id: str,
    request: MetaOperationRequest,
) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.open_chest(
            profile,
            chest_id,
            request.request_id,
        )
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _complete_chest_team_rewards(receipt)
    persist_player_data(player_id)
    return {
        "receipt": receipt,
        "meta_progression": meta_progression_service.view(profile),
        "profile": profile.to_view(),
    }


@app.post(
    "/profile/{player_id}/meta-progression/chests/{definition_id}/open-all"
)
@persistent_operation
@chest_economy_operation
def open_all_available_player_progression_chests(
    player_id: str,
    definition_id: str,
    request: MetaOperationRequest,
) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.open_all_available_chests(
            profile,
            definition_id,
            request.request_id,
        )
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _complete_chest_team_rewards(receipt)
    persist_player_data(player_id)
    return {
        "receipt": receipt,
        "meta_progression": meta_progression_service.view(profile),
        "profile": profile.to_view(),
    }


@app.post("/store/{player_id}/chests/{definition_id}/buy")
@persistent_operation
def buy_store_chest(
    player_id: str,
    definition_id: str,
    request: MetaOperationRequest,
) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.purchase_store_chest(
            profile,
            definition_id,
            request.request_id,
        )
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return {
        "receipt": receipt,
        "meta_progression": meta_progression_service.view(profile),
        "profile": profile.to_view(),
    }


def _player_store_view(profile, *, ad_protocol: str = "", ad_platform: str = "", premium_refund_policy: str = "") -> dict:
    policy = SEASON_PASS_REFUND_POLICY if int(datetime.now(timezone.utc).timestamp() * 1000) >= SEASON_PASS_REFUND_CUTOVER_MS else "legacy"
    view = store_view(
        profile,
        purchase_test_mode=PURCHASE_TEST_MODE,
        ad_test_mode=AD_TEST_MODE,
        premium_refund_policy=policy,
        platforms=AD_ROLLOUT.platform_view(
            STORE_VERIFIERS.platform_view(), player_id=profile.player_id,
            protocol=ad_protocol, platform=ad_platform,
        ),
    )
    if policy != "legacy" and premium_refund_policy != policy:
        # Old clients can keep their paid rights and all other products, but
        # cannot open a fresh pass checkout without displaying the new terms.
        view["season_pass"].update(purchasable=False, store_product_id=None, update_required=True)
    return view


STORE_ECONOMY_LOCK = Lock()


@contextmanager
def _store_economy_transaction(player_id: str):
    """Commit a profile and its purchase/refund ledger as one unit in production."""
    with _persistent_operation([player_id]), STORE_ECONOMY_LOCK:
        if not RUNTIME_STRICT:
            yield
            return
        try:
            with postgres_pool.joined_transaction():
                # The platform row serializes receipt decisions across workers.
                with platform_service._lock:
                    if player_data_repository.load(player_id) is not None:
                        player_data_store_service.load_player(player_id)
                    yield
        except BaseException:
            # A rolled-back database write must not leave a granted reward in
            # this process's cached profile for the next request.
            if player_data_repository.load(player_id) is not None:
                player_data_store_service.load_player(player_id)
            else:
                player_profile_service._profiles.pop(player_id, None)
            raise


@app.get("/store/{player_id}")
@persistent_operation
def get_player_store(player_id: str, ad_protocol: str = "", ad_platform: str = "", premium_refund_policy: str = "") -> dict:
    profile = player_profile_service.get_or_create(player_id)
    return _player_store_view(profile, ad_protocol=ad_protocol, ad_platform=ad_platform, premium_refund_policy=premium_refund_policy)


@app.post("/store/{player_id}/purchases")
def purchase_store_product(player_id: str, request: PurchaseRequest, ad_protocol: str = "", ad_platform: str = "", premium_refund_policy: str = "") -> dict:
    verified = None
    try:
        if request.provider in STORE_PROVIDERS:
            # Makbuz mağazanın sunucusundan doğrulanır; istemcinin işlem
            # kimliğine güvenilmez.
            verified = STORE_VERIFIERS.verify_purchase(
                request.provider,
                store_product_id(product_by_id(request.product_id)),
                transaction_id=request.transaction_id,
                purchase_token=request.purchase_token,
            )
            # Alım ödeme penceresinde bu hesaba bağlanır; aynı makbuz başka bir
            # hesapta yeniden kullanılamaz (makbuz kayıtları oyuncu başınadır).
            if verified.account_token != store_account_token(player_id):
                raise StoreVerificationError("Mağaza alımı bu hesaba ait değil.")
        with _store_economy_transaction(player_id):
            profile = player_profile_service.get_or_create(player_id)
            if verified is not None:
                ledger_entry = platform_service.store_receipt(
                    f"{verified.provider}:{verified.transaction_id}"
                )
                if ledger_entry is not None:
                    if ledger_entry.get("player_id") != player_id:
                        raise StoreVerificationError("Mağaza alımı bu hesaba ait değil.")
                    if ledger_entry.get("refunded"):
                        raise StoreVerificationError("Bu alım iade edilmiş.")
                    # A ledger without the player's receipt is corruption,
                    # never an invitation to grant the product a second time.
                    if ledger_entry["key"] not in profile.purchase_receipts:
                        raise PlatformServiceError("Mağaza makbuzu ve oyuncu kaydı uyuşmuyor.")
            policy = "legacy"
            if request.product_id == "season_pass_premium":
                key = f"{verified.provider}:{verified.transaction_id}" if verified is not None else f"{request.provider}:{request.transaction_id}"
                if key not in profile.purchase_receipts:
                    policy = policy_for_purchase(
                        SEASON_PASS_REFUND_POLICY, SEASON_PASS_REFUND_CUTOVER_MS,
                        verified.purchased_at_ms if verified is not None else int(datetime.now(timezone.utc).timestamp() * 1000),
                        request.premium_policy_ack,
                    )
            receipt = process_purchase(
                profile,
                request.product_id,
                request.provider,
                request.transaction_id,
                test_mode=PURCHASE_TEST_MODE,
                now_iso=datetime.now(timezone.utc).isoformat(),
                verified=verified,
                premium_refund_policy=policy,
            )
            queue_purchase_notice(profile, receipt, product_name=product_by_id(request.product_id)["name_tr"], product_id=request.product_id)
            persist_player_data(player_id)
            if verified is not None:
                platform_service.record_store_receipt(
                    receipt["key"],
                    player_id=player_id,
                    receipt=receipt,
                    purchase_token=verified.purchase_token,
                )
    except PremiumPolicyAcknowledgementRequired as exc:
        raise HTTPException(status_code=503, detail={"code": "premium_policy_ack_required", "message": str(exc)}) from exc
    except StoreVerificationError as exc:
        # Geçici doğrulama sorunu 503: istemci alımı onaylamadan saklar ve
        # yeniden gönderir. Kalıcı ret 422.
        raise HTTPException(
            status_code=503 if exc.retryable else 422,
            detail=str(exc),
        ) from exc
    except StoreError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (PlatformServiceError, PlayerDataStoreError, PremiumRecoveryError) as exc:
        raise HTTPException(status_code=503, detail="Mağaza kaydı tamamlanamadı; yeniden dene.") from exc
    # Google Play: hak kaydedildikten sonra alım tüketilir; tüketilmezse
    # istemci aynı belirteçle yeniden gönderir ve ürün ikinci kez verilmez.
    try:
        if (
            verified is not None
            and verified.provider == "google_play"
            and not receipt.get("consumed")
            and STORE_VERIFIERS.google_play is not None
            and STORE_VERIFIERS.google_play.consume(verified)
        ):
            with _store_economy_transaction(player_id):
                profile = player_profile_service.get_or_create(player_id)
                mark_purchase_consumed(profile, receipt["key"])
                persist_player_data(player_id)
            receipt = {**receipt, "consumed": True}
    except (PlatformServiceError, PlayerDataStoreError, StoreVerificationError) as exc:
        # The grant is already committed; a retry replays the receipt and can
        # finish the provider consumption without issuing the reward again.
        raise HTTPException(status_code=503, detail="Alım kaydedildi; mağaza onayı yeniden denenecek.") from exc
    return {
        "receipt": receipt,
        "store": _player_store_view(profile, ad_protocol=ad_protocol, ad_platform=ad_platform, premium_refund_policy=premium_refund_policy),
        "meta_progression": meta_progression_service.view(profile),
        "profile": profile.to_view(),
    }


STORE_REFUND_LOCK = Lock()


def _existing_player_profile(player_id: str):
    """Kayıtlı oyuncunun profili; hesap silinmişse None (yeni profil açılmaz)."""
    if RUNTIME_STRICT:
        PERSISTENT_STATE.touch(player_id)
    profile = player_profile_service._profiles.get(player_id)
    if profile is not None:
        return profile
    if player_data_repository.load(player_id) is None:
        return None
    player_data_store_service.load_player(player_id)
    return player_profile_service._profiles.get(player_id)


def _apply_store_refund(
    *,
    provider: str,
    source: str,
    transaction_id: str = "",
    purchase_token: str = "",
    reversed_refund: bool = False,
    event_id: str = "",
    event_at_ms: int = 0,
) -> dict:
    """İade edilen alımın verdiğini geri alır; iade geri çevrildiyse yeniden verir.

    Makbuz defteri alımın hangi oyuncuya ait olduğunu ve ne verdiğini tutar.
    Aynı bildirim yeniden gelse de değişiklik bir kez uygulanır (kilit ve
    defterdeki ``refunded`` durumu).
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    with STORE_REFUND_LOCK:
        entry = platform_service.find_store_receipt(
            provider,
            transaction_id=transaction_id,
            purchase_token=purchase_token,
        )
        if entry is None:
            logging.getLogger(__name__).warning(
                "Store refund notification did not match a recorded receipt (%s)", provider
            )
            return {"matched": False}
        player_id = str(entry["player_id"])
        with _store_economy_transaction(player_id):
            if event_id and platform_service.store_notification_seen(event_id):
                return {"matched": True, "changed": False, "duplicate": True}
            # Re-read after acquiring the shared database row lock: another
            # worker may already have processed this provider notification.
            entry = platform_service.find_store_receipt(
                provider,
                transaction_id=transaction_id,
                purchase_token=purchase_token,
            )
            if entry is None:
                return {"matched": False}
            last_event_at_ms = int(entry.get("refund_event_at_ms") or 0)
            if event_at_ms and event_at_ms < last_event_at_ms:
                if event_id:
                    platform_service.remember_store_notification(event_id)
                return {"matched": True, "changed": False, "stale": True}
            if bool(entry.get("refunded")) != reversed_refund:
                if event_at_ms > last_event_at_ms:
                    platform_service.mark_store_receipt_refunded(
                        entry["key"], refunded=bool(entry.get("refunded")), source=source,
                        at=now_iso, event_at_ms=event_at_ms,
                    )
                if event_id:
                    platform_service.remember_store_notification(event_id)
                return {"matched": True, "changed": False}
            profile = _existing_player_profile(player_id)
            changes: dict = {}
            effect: dict | None = None
            if profile is not None:
                currency = str((entry.get("granted") or {}).get("currency") or "")
                before = int(getattr(profile, currency)) if currency in CURRENCIES else 0
                changes = (
                    restore_refunded_purchase(profile, entry, now_iso=now_iso)
                    if reversed_refund
                    else revoke_purchase(profile, entry, now_iso=now_iso)
                )
                if not reversed_refund and currency in CURRENCIES:
                    effect = refund_effect(entry, changes, before)
                elif not reversed_refund and changes.get("premium_refund_policy"):
                    effect = {"premium_resources": changes["premium_resources"]}
                persist_player_data(player_id)
            platform_service.mark_store_receipt_refunded(
                entry["key"],
                refunded=not reversed_refund,
                source=source,
                at=now_iso,
                event_at_ms=event_at_ms,
                refund_effect=effect,
            )
            if profile is not None:
                title, body = store_refund_message(
                    entry, reversed_refund=reversed_refund, changes=changes,
                    language=player_settings_service.get_or_create(player_id).language,
                )
                # The inbox and push outbox must commit with the balance and
                # receipt. A failed notification retries the whole transaction.
                platform_service.queue_notification(player_id, title, body)
            if event_id:
                platform_service.remember_store_notification(event_id)
    return {"matched": True, "changed": True, "player_found": profile is not None, "changes": changes}


def _review_store_refund_publisher_error(
    receipt_key: str, *, case_id: str, reviewed_by: str, apply: bool = False
) -> dict:
    """Private operator workflow after verifying delivery/server evidence.

    No HTTP endpoint, client flag or store reason code can invoke this review.
    Dry-run is the default. Actual operator execution must use the current
    release's private runtime and the same joined transaction as purchases.
    """
    if not all(re.fullmatch(r"[A-Za-z0-9._/-]{1,80}", value) for value in (case_id, reviewed_by)):
        raise ValueError("Geçerli inceleme referansı ve inceleyen gereklidir.")
    now_iso = datetime.now(timezone.utc).isoformat()
    with STORE_REFUND_LOCK:
        entry = platform_service.store_receipt(receipt_key)
        if entry is None:
            raise ValueError("İncelenecek makbuz bulunamadı.")
        with _store_economy_transaction(str(entry["player_id"])):
            entry = platform_service.store_receipt(receipt_key)
            if entry is None:
                raise ValueError("İncelenecek makbuz bulunamadı.")
            if publisher_error_verified(entry):
                return {"applied": False, "duplicate": True, "correction": 0}
            profile = _existing_player_profile(str(entry["player_id"]))
            if profile is None:
                raise ValueError("Oyuncu artık mevcut değil; hesap yeniden oluşturulmadı.")
            premium_corrections, premium_effect = premium_publisher_error_correction(profile, entry)
            correction, effect = publisher_error_correction(entry)
            if premium_corrections:
                effect = premium_effect
            result = {"applied": False, "duplicate": False, "correction": correction}
            if premium_corrections:
                result["premium_corrections"] = premium_corrections
            if not apply:
                return result
            platform_service.record_store_refund_review(
                receipt_key, case_id=case_id, reviewed_by=reviewed_by, at=now_iso,
                refund_effect=effect if entry.get("refunded") else None,
            )
            if premium_corrections:
                apply_premium_publisher_error_correction(profile, entry, premium_corrections, effect)
                language = player_settings_service.get_or_create(str(entry["player_id"])).language
                platform_service.queue_notification(
                    str(entry["player_id"]), "Refund correction" if language == "en" else "İade düzeltildi",
                    "Premium resource deficits caused by a verified publisher error were corrected. Support: gridshardgame@gmail.com" if language == "en" else
                    "Doğrulanmış yayıncı hatasından oluşan premium kaynak açıkları düzeltildi. Destek: gridshardgame@gmail.com",
                )
                persist_player_data(str(entry["player_id"]))
            if correction:
                currency = effect["currency"]
                setattr(profile, currency, int(getattr(profile, currency)) + correction)
                changes = {"currency": currency, "amount": correction, "balance": int(getattr(profile, currency))}
                language = player_settings_service.get_or_create(str(entry["player_id"])).language
                _, body = store_refund_message(entry, reversed_refund=True, changes=changes, language=language)
                title = "Refund correction" if language == "en" else "İade düzeltildi"
                platform_service.queue_notification(str(entry["player_id"]), title, body)
                persist_player_data(str(entry["player_id"]))
            return {**result, "applied": True}


def _handle_google_store_notification(notification: dict) -> dict:
    if notification["ignored"]:
        return {"ok": True, "ignored": notification["ignored"]}
    if not notification["voided"]:
        # Test, tek seferlik alım ve abonelik bildirimleri: alım akışı ve
        # istemci kurtarması bunları zaten işler.
        return {"ok": True, "ignored": "test" if notification["test"] else "type"}
    event_id = f"google:{notification['notification_id']}"
    if platform_service.store_notification_seen(event_id):
        return {"ok": True, "duplicate": True}
    result = _apply_store_refund(
        provider="google_play",
        source="google_rtdn",
        transaction_id=notification["order_id"],
        purchase_token=notification["purchase_token"],
        event_id=event_id,
    )
    if not result.get("matched"):
        # Provider notifications can precede the client purchase callback.
        # A success acknowledgement here would permanently lose the refund.
        raise HTTPException(status_code=503, detail="Makbuz henüz kayıtlı değil; bildirim yeniden denenecek.")
    return {"ok": True, **result}


@app.post("/billing/google/rtdn")
async def google_play_rtdn(request: Request) -> dict:
    """Google Play gerçek zamanlı geliştirici bildirimi (Pub/Sub itme).

    Kimlik Bearer oturumuyla değil, Google'ın imzaladığı OIDC belirteciyle
    doğrulanır. 2xx bildirimi onaylar; hata kodunda Pub/Sub yeniden dener.
    Yalnız iade (voided purchase) işlenir.
    """
    verifier = STORE_VERIFIERS.google_notifications
    if verifier is None:
        raise HTTPException(status_code=404, detail="Google Play bildirimleri bu sunucuda kapalı.")
    body = await request.body()
    try:
        notification = verifier.verify(request.headers.get("authorization"), body)
    except StoreVerificationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return await asyncio.to_thread(_handle_google_store_notification, notification)


class AppStoreNotificationRequest(BaseModel):
    signedPayload: str


def _handle_app_store_notification(notification: dict, *, source: str = "app_store_notification") -> dict:
    kind = notification["type"]
    if notification["ignored"]:
        return {"ok": True, "ignored": notification["ignored"]}
    if kind not in {"REFUND", "REFUND_REVERSED"} or not notification["transaction_id"]:
        return {"ok": True, "ignored": kind.lower() or "type"}
    event_id = "apple:" + (
        notification["notification_id"] or f"{kind}:{notification['transaction_id']}"
    )
    if platform_service.store_notification_seen(event_id):
        return {"ok": True, "duplicate": True}
    result = _apply_store_refund(
        provider="app_store",
        source=source,
        transaction_id=notification["transaction_id"],
        reversed_refund=kind == "REFUND_REVERSED",
        event_id=event_id,
        event_at_ms=int(notification.get("signed_date") or 0),
    )
    if not result.get("matched"):
        raise HTTPException(status_code=503, detail="Makbuz henüz kayıtlı değil; bildirim yeniden denenecek.")
    return {"ok": True, **result}


@app.post("/billing/app-store/notifications")
def app_store_notification(request: AppStoreNotificationRequest) -> dict:
    """App Store Server Notifications V2.

    ``REFUND`` alımın verdiğini geri alır, ``REFUND_REVERSED`` yeniden verir;
    diğer türler onaylanıp geçilir. İmza Apple kök sertifikasına kadar
    doğrulanır; hatalı imza 403 (Apple yeniden dener).
    """
    verifier = STORE_VERIFIERS.app_store
    if verifier is None:
        raise HTTPException(status_code=404, detail="App Store bildirimleri bu sunucuda kapalı.")
    try:
        notification = verifier.verify_notification(request.signedPayload)
    except StoreVerificationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return _handle_app_store_notification(notification)


def _handle_google_voided_purchase(voided: dict) -> dict:
    order_id = str(voided.get("order_id") or "")
    purchase_token = str(voided.get("purchase_token") or "")
    event_id = "google-voided:" + (
        order_id or "token-" + hashlib.sha256(purchase_token.encode("utf-8")).hexdigest()[:40]
    )
    if platform_service.store_notification_seen(event_id):
        return {"ok": True, "duplicate": True}
    result = _apply_store_refund(
        provider="google_play", source="google_voided_purchases",
        transaction_id=order_id, purchase_token=purchase_token, event_id=event_id,
    )
    if not result.get("matched"):
        raise HTTPException(status_code=503, detail="Makbuz henüz kayıtlı değil; iade yeniden denenecek.")
    return {"ok": True, **result}


store_reconciler = StoreReconciler(
    verifiers=lambda: STORE_VERIFIERS,
    state=platform_service,
    handle_google_voided=_handle_google_voided_purchase,
    handle_app_store_notification=_handle_app_store_notification,
)


@app.get("/ads/admob/ssv")
def admob_ssv_callback(request: Request) -> dict:
    """AdMob ödüllü reklam sunucu doğrulaması (SSV) geri çağrısı.

    Kimlik doğrulaması Bearer belirteciyle değil, Google'ın ECDSA imzasıyla
    yapılır; bu yüzden korumalı oyuncu yolları dışındadır.
    """
    if STORE_VERIFIERS.admob is None:
        raise HTTPException(status_code=404, detail="AdMob doğrulaması bu sunucuda kapalı.")
    try:
        view = STORE_VERIFIERS.admob.verify(request.url.query)
    except StoreVerificationError as exc:
        # Fixed reason codes only: never log callback URLs, signatures or IDs.
        reason = getattr(exc, "reason", "")
        logging.getLogger(__name__).warning(
            "admob_ssv_rejected reason=%s",
            reason if reason in ADMOB_REJECTION_REASONS else "verification_failed",
        )
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if view.get("configuration_probe"):
        # Even in live mode a signed panel check must never read/create a
        # profile, record a transaction, or grant any reward.
        logging.getLogger(__name__).info("admob_ssv_configuration_probe_verified")
        return {"ok": True, "ignored": True}
    if not AD_ROLLOUT.permits_player(view["user_id"]):
        return {"ok": True, "ignored": True}
    # Provider verification/key refresh is outside the economic transaction.
    with _persistent_operation([view["user_id"]]):
        profile = _existing_player_profile(view["user_id"])
        if profile is None:
            return {"ok": True, "ignored": True}
        if record_verified_ad_view(profile, view, now_iso=datetime.now(timezone.utc).isoformat()):
            persist_player_data(view["user_id"])
    return {"ok": True}


@app.post("/profile/{player_id}/battles/{battle_id}/ad-reward")
@persistent_operation
def claim_battle_ad_reward(
    player_id: str,
    battle_id: str,
    request: AdRewardRequest,
) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    verified_view = None
    try:
        if request.provider == "admob" and STORE_VERIFIERS.admob is not None:
            if not AD_ROLLOUT.platform_view(
                STORE_VERIFIERS.platform_view(), player_id=player_id,
                protocol=request.ad_protocol, platform=request.ad_platform,
            )["ad_platforms"]["admob"]:
                raise StoreError("Bu uygulama sürümü veya hesap için reklam henüz açık değil.")
            # Ödül ancak AdMob'un imzalı geri çağrısı bu savaş için geldiyse verilir.
            existing = profile.ad_reward_receipts.get(battle_id)
            if existing is None:
                verified_view = verified_ad_view_for_battle(profile, battle_id)
        else:
            verify_ad_view(request.provider, test_mode=AD_TEST_MODE)
        durable_result = PostgresBattleResults(postgres_pool).player_result(battle_id, player_id) if RUNTIME_STRICT else None
        if RUNTIME_STRICT and durable_result is None:
            raise PlayerProgressionError("Bu savaşın kalıcı sonucu bulunamadı; reklam ödülü verilemez.")
        receipt = player_progression_service.grant_ad_bonus(
            battle_id,
            player_id,
            now_iso=datetime.now(timezone.utc).isoformat(),
            durable_result=durable_result,
        )
    except (StoreError, PlayerProgressionError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if verified_view is not None:
        mark_ad_view_claimed(profile, verified_view)
    persist_player_data(player_id)
    return {"receipt": receipt, "profile": profile.to_view()}


@app.put("/profile/{player_id}/meta-progression/core")
@persistent_operation
def select_player_core_type(
    player_id: str,
    request: CoreSelectionRequest,
) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        meta_progression_service.select_core(profile, request.core_type_id)
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return meta_progression_service.view(profile)


@app.post(
    "/profile/{player_id}/meta-progression/cores/{core_type_id}/skills/{skill_id}"
)
@persistent_operation
def unlock_player_core_skill(
    player_id: str,
    core_type_id: str,
    skill_id: str,
    request: MetaOperationRequest,
) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.unlock_core_skill(
            profile,
            core_type_id,
            skill_id,
            request.request_id,
        )
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return {
        "receipt": receipt,
        "meta_progression": meta_progression_service.view(profile),
    }


@app.post("/profile/{player_id}/meta-progression/cores/{core_type_id}/upgrade")
@persistent_operation
def upgrade_player_core(player_id: str, core_type_id: str, request: MetaOperationRequest) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.upgrade_core(profile, core_type_id, request.request_id)
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return {"receipt": receipt, "meta_progression": meta_progression_service.view(profile), "profile": profile.to_view()}


@app.post("/profile/{player_id}/meta-progression/modules/{module_id}/talents/{tier}/{choice}")
@persistent_operation
def choose_player_module_talent(player_id: str, module_id: str, tier: str, choice: str, request: MetaOperationRequest) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.choose_module_talent(profile, module_id, tier, choice, request.request_id)
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return {"receipt": receipt, "meta_progression": meta_progression_service.view(profile), "profile": profile.to_view()}


@app.post("/profile/{player_id}/meta-progression/modules/{module_id}/talents/reset")
@persistent_operation
def reset_player_module_talents(
    player_id: str,
    module_id: str,
    request: MetaOperationRequest,
) -> dict:
    profile = player_profile_service.get_or_create(player_id)
    try:
        receipt = meta_progression_service.reset_module_talents(
            profile,
            module_id,
            request.request_id,
        )
    except MetaProgressionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return {
        "receipt": receipt,
        "meta_progression": meta_progression_service.view(profile),
        "profile": profile.to_view(),
    }


def _event_activity_calendar(moment, profile=None):
    periods = activity_periods()
    deck_lab = _s3_activity_enabled()
    expedition_enabled = RUNTIME_STRICT or os.environ.get('GRIDSHARD_EXPEDITION_LOCAL') == '1'
    breakpoint_period = breakpoint_event.open_period(moment)
    breakpoint_preview = not breakpoint_period and _breakpoint_preview_enabled()
    active = {
        'mirror-circuit': bool(mirror_circuit_event.open_period(moment)),
        'current-storm': current_storm_event.available(moment),
        'random-deck': deck_lab and random_deck_event.available(moment, scheduled=RUNTIME_STRICT),
        'circuit-expedition': expedition_enabled and _expedition_can_start(moment),
        'gate-defense': bool(gate_defense_event.open_period(moment)),
        'breakpoint': bool(breakpoint_period or breakpoint_preview),
        'eight-deployments': bool(eight_deployments_event.open_period(moment)),
        'lock-trial': bool(lock_trial_event.open_period(moment)),
        'brace-trial': bool(brace_trial_event.open_period(moment)),
        'countershot-trial': bool(countershot_trial_event.open_period(moment)),
        'deck-relay': bool(deck_relay_event.open_period(moment)),
        'signal-line': bool(signal_line_event.open_period(moment)),
        'team-supply': bool(team_shared_goal.active_period(moment)),
    }
    details = {'random-deck': deck_lab}
    if profile:
        details.update({
            'mirror-circuit': bool((mirror_circuit_event.status(profile, moment) or {}).get('pending')),
            'current-storm': bool((current_storm_event.status(profile, moment) or {}).get('pending')),
            'circuit-expedition': expedition_enabled and bool(profile.pve_expedition_state.get('run')),
            'team-supply': bool(team_shared_goal.view(team_service, profile, moment)['pending']),
            'breakpoint': _running_fixed_local_event(profile.player_id, breakpoint_event.MATCH_TYPE) is not None,
            'eight-deployments': _running_fixed_local_event(profile.player_id, eight_deployments_event.MATCH_TYPE) is not None,
            'lock-trial': _running_fixed_local_event(profile.player_id, lock_trial_event.MATCH_TYPE) is not None,
            'countershot-trial': _running_fixed_local_event(profile.player_id, countershot_trial_event.MATCH_TYPE) is not None,
            'deck-relay': bool(deck_relay_event.continuation(profile, moment)
                               or _running_fixed_local_event(profile.player_id, deck_relay_event.MATCH_TYPE)),
            'brace-trial': _running_fixed_local_event(profile.player_id, brace_trial_event.MATCH_TYPE) is not None,
            'signal-line': _running_fixed_local_event(profile.player_id, signal_line_event.MATCH_TYPE) is not None,
            'gate-defense': not active['gate-defense'] and (
                _running_gate_defense(profile.player_id) is not None or gate_daily.has_results(team_service)
            ),
        })
    return {'server_time': moment.isoformat(), 'entries': {
        identity: {**activity_window(identity, moment, periods, active=is_open),
                   'details_available': bool(details.get(identity)),
                   **({'test': True} if identity == 'breakpoint' and breakpoint_preview else {})}
        for identity, is_open in active.items()
    }}


@app.get("/events")
@persistent_operation
def get_events(player_id: str | None = Query(None)) -> dict:
    """Competition hub plus viewer registration/readiness state."""
    view = _events_view()
    tournament = view["team_tournament"]
    standings = tournament.get("standings", [])
    # Member visibility is applied after scheduling and team scoring so a
    # hidden individual can still play and contribute to their team.
    tournament["standings"] = [
        row if row["is_ai"] else {**row, "members": [
            member for member in row["members"] if competition_eligible(member["player_id"])
        ]}
        for row in standings
    ]
    if not player_id:
        view["activity_calendar"] = _event_activity_calendar(player_profile_service.now())
        return view
    profile = _team_member_profile(player_id)
    view["activity_calendar"] = _event_activity_calendar(player_profile_service.now(), profile)
    week_id = str(view["weekly_tournament"]["period"]["id"])
    eligible = player_features_eligible(player_id)
    team = team_service.team_for_player(player_id)
    viewer_team_id = str(team.get("team_id") or "") if team else ""
    registered_team_ids = set(tournament.get("registered_team_ids") or [])
    roster_member = any(
        member["player_id"] == player_id
        for row in standings
        if row["team_id"] == viewer_team_id
        for member in row["members"]
    )
    open_leg = team_tournament_open_leg(tournament, player_id)
    view["viewer"] = {
        "player_id": player_id,
        "competition_eligible": eligible,
        "ranking_visible": competition_eligible(player_id),
        "weekly_registered": profile.weekly_tournament_registered_period == week_id,
        "weekly_entry_fee": int(view["weekly_tournament"].get("entry_fee", 0)),
        "weekly_trophies_earned": (
            profile.weekly_tournament_trophies_earned
            if profile.weekly_tournament_registered_period == week_id
            else 0
        ),
        "team_id": viewer_team_id or profile.team_id,
        "team_owner": bool(team and team.get("owner_id") == player_id),
        "team_registered": viewer_team_id in registered_team_ids,
        "team_roster_member": roster_member,
        "team_registration_open": eligible and bool(tournament.get("registration_open")),
        "team_next_leg": (
            {
                "fixture_id": open_leg["fixture"]["fixture_id"],
                "leg": open_leg["leg"]["leg"],
                "battle_session_id": open_leg["leg"]["battle_session_id"],
            }
            if open_leg
            else None
        ),
    }
    return view


@app.post("/events/weekly/register")
@persistent_operation
def register_weekly_tournament(request: EventRegistrationOperation) -> dict:
    if not player_features_eligible(request.player_id):
        raise HTTPException(status_code=403, detail="Derecesiz hesaplar turnuvalara kaydolamaz.")
    now = datetime.now(timezone.utc)
    if not launch_status(now)["active"]:
        raise HTTPException(status_code=422, detail="Turnuva başlangıcı bekleniyor.")
    profile = _team_member_profile(request.player_id)
    # Registration resets weekly counters, so materialize an unopened reward
    # from the just-closed week before advancing the period.
    _settle_competition_rewards(request.player_id)
    view = _events_view(now)
    period_id = str(view["weekly_tournament"]["period"]["id"])
    entry_fee = int(view["weekly_tournament"].get("entry_fee", 100))
    if profile.weekly_tournament_registered_period != period_id:
        if new_content_paused('competitions'):
            raise HTTPException(status_code=422,detail='Yeni turnuva kayıtları geçici olarak durduruldu; kazanılmış hakların korunuyor.')
        if profile.circuit_credits < entry_fee:
            raise HTTPException(status_code=422, detail="Turnuva katılımı için yeterli Devre Kredisi yok.")
        profile.circuit_credits -= entry_fee
        profile.weekly_tournament_registered_period = period_id
        profile.weekly_tournament_period = period_id
        profile.weekly_tournament_matches = 0
        profile.weekly_tournament_wins = 0
        profile.weekly_tournament_trophies_earned = 0
        persist_player_data(request.player_id)
    return get_events(request.player_id)


@app.post("/events/team/register")
@persistent_operation
def register_team_tournament(request: EventRegistrationOperation) -> dict:
    if not player_features_eligible(request.player_id):
        raise HTTPException(status_code=403, detail="Derecesiz hesaplar turnuvalara kaydolamaz.")
    now = datetime.now(timezone.utc)
    if not launch_status(now, team=True)["active"]:
        raise HTTPException(status_code=422, detail="Takım turnuvası başlangıcı bekleniyor.")
    profile = _team_member_profile(request.player_id)
    _settle_competition_rewards(request.player_id)
    team = team_service.team_for_player(request.player_id)
    if team is None:
        raise HTTPException(status_code=422, detail="Takım turnuvası için bir takıma katılmalısın.")
    if team.get("owner_id") != request.player_id:
        raise HTTPException(status_code=422, detail="Takım turnuvasına yalnız takım lideri kayıt yapabilir.")
    period_id = team_tournament_period_id(now)
    if new_content_paused('competitions') and str(team.get('team_id')) not in team_service.tournament_state(period_id).get('registrations',{}):
        raise HTTPException(status_code=422,detail='Yeni turnuva kayıtları geçici olarak durduruldu; kazanılmış hakların korunuyor.')
    if not team_tournament_registration_open(period_id, now):
        raise HTTPException(
            status_code=422,
            detail="Takım turnuvası kaydı yalnız dönemin ilk üç gününde açıktır; bu dönemin kayıt süresi doldu.",
        )
    try:
        team_service.register_tournament(
            str(team.get("team_id")),
            period_id,
            registered_by=request.player_id,
            roster=_team_roster_snapshot(team),
        )
    except TeamServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    profile.team_tournament_registered_period = period_id
    persist_player_data(request.player_id)
    return get_events(request.player_id)


@app.post("/events/team/fixtures/{fixture_id}/check-in")
@persistent_operation
def check_in_team_tournament_fixture(
    fixture_id: str,
    request: EventRegistrationOperation,
) -> dict:
    """Oyuncunun bu haftaki sıradaki maç ayağına girer (önce ilk maç, sonra rövanş)."""
    view = get_events(request.player_id)
    tournament = view["team_tournament"]
    if tournament.get("status") in {"waiting_for_launch", "waiting_for_participants"} or not player_features_eligible(request.player_id):
        raise HTTPException(status_code=422, detail="Turnuva kayıt bekliyor.")
    if not view.get("viewer", {}).get("team_registered"):
        raise HTTPException(status_code=422, detail="Takım bu turnuvaya kayıtlı değil.")
    fixture = next(
        (
            item
            for item in tournament.get("fixtures", [])
            if item.get("fixture_id") == fixture_id
        ),
        None,
    )
    if fixture is None:
        raise HTTPException(status_code=404, detail="Turnuva eşleşmesi bulunamadı.")
    if fixture.get("status") != "live":
        raise HTTPException(
            status_code=422,
            detail="Turnuva maçları her hafta Cuma, Cumartesi ve Pazar oynanır.",
        )
    pairing = next(
        (
            item
            for item in fixture.get("member_pairings", [])
            if request.player_id in {item.get("home_player_id"), item.get("away_player_id")}
        ),
        None,
    )
    if pairing is None:
        raise HTTPException(status_code=422, detail="Bu fikstürde oyuncuya atanmış maç yok.")
    located = team_tournament_open_leg(tournament, request.player_id, fixture_id)
    if located is None:
        raise HTTPException(status_code=422, detail="Bu haftanın iki maçını da oynadın.")
    leg = located["leg"]
    opponent_id = (
        pairing["away_player_id"]
        if pairing["home_player_id"] == request.player_id
        else pairing["home_player_id"]
    )
    session_id = str(leg["battle_session_id"])
    # Sonucu yazılamamış bitmiş bir oturum kalmışsa önce sonucu kaydedilir.
    try:
        existing = pvp_service.get_session(session_id)
    except PvPSessionError:
        existing = None
    if existing is not None and existing.engine.state.status == BattleStatus.FINISHED:
        _record_team_tournament_leg(existing.engine.state)
        raise HTTPException(
            status_code=409,
            detail="Bu maç tamamlandı ve sonucu kaydedildi; sıradaki maç için yeniden gir.",
        )
    bot = next((item for item in BOTS if str(item.get("id")) == opponent_id), None)
    if bot is not None:
        pair = MatchmakingPair(
            match_id=session_id,
            player_a_id=request.player_id,
            player_b_id=opponent_id,
            rating_difference=abs(
                int(_team_member_profile(request.player_id).rating)
                - int(bot.get("rating", 0))
            ),
            opponent_type="ai",
        )
        _create_matchmaking_ai_session(
            pair,
            bot_override=bot,
            match_type_override="team_tournament",
            ranked_eligible_override=False,
        )
        battle = {
            "session_id": session_id,
            "players": [request.player_id, opponent_id],
            "opponent_type": "ai",
            "match_type": "team_tournament",
        }
    else:
        battle = _create_unranked_social_session(
            session_id,
            request.player_id,
            str(opponent_id),
            match_type="team_tournament",
        )
    return {"fixture": fixture, "pairing": pairing, "leg": leg, "battle": battle}


def _daily_meta_view(profile) -> dict:
    catalog = daily_meta_catalog_view()
    meta = (
        daily_meta_by_id(profile.daily_meta_id)
        if profile.daily_meta_day == catalog["day"]
        else None
    )
    return {
        **catalog,
        "selected": meta is not None,
        "requires_roll": meta is None,
        "meta": meta,
    }


@app.get("/profile/{player_id}/daily-meta")
@persistent_operation
def get_player_daily_meta(player_id: str) -> dict:
    """Return the player's immutable choice for the current UTC day."""
    return _daily_meta_view(_team_member_profile(player_id))


@app.post("/profile/{player_id}/daily-meta/roll")
@persistent_operation
def roll_player_daily_meta(
    player_id: str,
    request: MetaOperationRequest,
) -> dict:
    """Roll one of seven equal-probability metas once per player and UTC day."""
    with DAILY_META_ROLL_LOCK:
        profile = _team_member_profile(player_id)
        current = _daily_meta_view(profile)
        if current["selected"]:
            return {**current, "replayed": True, "request_id": request.request_id}

        selected = DAILY_META_DEFINITIONS[
            secrets.randbelow(len(DAILY_META_DEFINITIONS))
        ]
        profile.daily_meta_day = current["day"]
        profile.daily_meta_id = selected["id"]
        persist_player_data(player_id)
        return {
            **_daily_meta_view(profile),
            "replayed": False,
            "request_id": request.request_id,
        }


@app.post("/profile/{player_id}/engagement/missions/{mission_id}/claim")
@persistent_operation
def claim_daily_mission_reward(
    player_id: str,
    mission_id: str,
    request: MetaOperationRequest | None = None,
) -> dict:
    before_profile = player_profile_service.get_or_create(player_id)
    tier_before = int(before_profile.engagement_view()["current_tier"])
    try:
        profile = player_profile_service.claim_daily_mission(
            player_id,
            mission_id,
            request_id=request.request_id if request else None,
        )
    except PlayerProfileError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    persist_player_data(player_id)
    view = profile.to_view()
    tier_after = int(view["engagement"]["current_tier"])
    mission_receipt = (
        dict(profile.engagement_claim_receipts[request.request_id])
        if request
        and request.request_id in profile.engagement_claim_receipts
        else None
    )
    return {
        **view,
        "daily_mission_receipt": mission_receipt,
        "tier_advanced": _tier_advanced_payload(
            player_id,
            f"mission:{mission_id}",
            tier_before,
            tier_after,
        ),
    }


@app.post("/profile/{player_id}/engagement/season-missions/{mission_id}/claim")
@persistent_operation
def claim_season_mission_reward(player_id: str, mission_id: str, request: SeasonMissionClaimRequest) -> dict:
    with _store_economy_transaction(player_id):
        before = player_profile_service.get_or_create(player_id)
        tier_before = int(before.engagement_view()["current_tier"])
        try:
            receipt = player_profile_service.claim_season_mission(
                player_id, mission_id, season_id=request.season_id,
                day_key=request.day_key, request_id=request.request_id,
            )
        except PlayerProfileError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        profile = player_profile_service.get_or_create(player_id)
        persist_player_data(player_id)
        view = profile.to_view()
        return {**view, "season_mission_receipt": receipt,
                "tier_advanced": _tier_advanced_payload(player_id, f"season-mission:{mission_id}",
                    tier_before, int(view["engagement"]["current_tier"]))}


@app.post("/profile/{player_id}/engagement/login/{day}/claim")
@persistent_operation
def claim_login_period_reward(
    player_id: str,
    day: int,
    request: MetaOperationRequest | None = None,
) -> dict:
    try:
        receipt = player_profile_service.claim_login_reward(
            player_id,
            day,
            request_id=request.request_id if request else None,
        )
    except PlayerProfileError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    profile = player_profile_service.get_or_create(player_id)
    persist_player_data(player_id)
    return {
        **profile.to_view(),
        "daily_login_receipt": receipt,
    }


def _tier_advanced_payload(
    player_id: str,
    source: str,
    tier_before: int,
    tier_after: int,
) -> dict | None:
    if tier_after <= tier_before:
        return None
    return {
        "event_id": f"{season_descriptor()['id']}:{player_id}:{source}:{tier_after}",
        "season_id": season_descriptor()["id"],
        "tier_before": tier_before,
        "tier_after": tier_after,
    }


def _uses_chest_mailbox(protocol: str) -> bool:
    if protocol not in {"", "inbox-v1", "stock-v1"}:
        raise HTTPException(status_code=422, detail="Bilinmeyen sandık teslim yöntemi.")
    return protocol in {"inbox-v1", "stock-v1"}


@app.post("/profile/{player_id}/engagement/tiers/{tier}/claim")
@persistent_operation
def claim_season_tier_reward(
    player_id: str,
    tier: int,
    request: MetaOperationRequest | None = None,
    chest_delivery: str = "",
) -> dict:
    use_mailbox = _uses_chest_mailbox(chest_delivery)
    before_profile = player_profile_service.get_or_create(player_id)
    tier_before = int(before_profile.engagement_view()["current_tier"])
    engagement_request_id = request.request_id if request else None
    replayed = bool(
        engagement_request_id
        and engagement_request_id in before_profile.engagement_claim_receipts
    )
    try:
        profile = player_profile_service.claim_season_tier(
            player_id,
            tier,
            request_id=engagement_request_id,
        )
    except PlayerProfileError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    reward = next(
        (item for item in SEASON_REWARD_TRACK if int(item["tier"]) == tier),
        None,
    )
    historical = before_profile.engagement_claim_receipts.get(engagement_request_id, {}) if replayed else {}
    if historical:
        reward = historical
    reward_season = historical.get('season_id', profile.active_meta_season_id)
    chest_receipt = None
    chest_definition_ids = {
        "bronze": "field_3h",
        "silver": "circuit_8h",
        "gold": "core_24h",
        "diamond": "diamond_24h",
    }
    chest_request_id = f"season-tier:{profile.player_id}:{reward_season}:{tier}"
    delivery = None
    nested_count = (historical.get('additional_chest_count', int(bool(reward and reward.get('chest_tier'))))
                    if historical else additional_chest_count(profile, tier))
    has_nested_chest = bool(reward and nested_count)
    if has_nested_chest and replayed:
        chest_receipt = profile.chest_receipts.get(chest_request_id)
        if chest_delivery == "stock-v1" and not chest_receipt:
            delivery = meta_progression_service.stock_reward_chest(
                profile, chest_definition_ids[str(reward["chest_tier"])],
                f"season-tier:{reward_season}:{tier}", chest_request_id)
    elif has_nested_chest:
        award = (meta_progression_service.stock_reward_chest if chest_delivery == "stock-v1"
                 else meta_progression_service.deliver_reward_chest if use_mailbox
                 else meta_progression_service.award_instant_chest)
        result = award(
            profile,
            chest_definition_ids[str(reward["chest_tier"])],
            f"season-tier:{reward_season}:{tier}",
            chest_request_id,
        )
        if use_mailbox:
            delivery = result
        else:
            chest_receipt = result
    if has_nested_chest and replayed and not chest_receipt and not delivery:
        delivery = {"message_id": chest_request_id, "definition_id": chest_definition_ids[str(reward["chest_tier"])], "delivered": True}
    persist_player_data(player_id)
    view = profile.to_view()
    tier_after = int(view["engagement"]["current_tier"])
    season_reward_receipt = (
        dict(profile.engagement_claim_receipts[engagement_request_id])
        if engagement_request_id
        and engagement_request_id in profile.engagement_claim_receipts
        else {**earned_season_reward(profile, tier), 'kind': 'tiers', 'tier': tier, 'season_id': reward_season}
    )
    return {
        **view,
        "season_reward_receipt": season_reward_receipt,
        "season_chest_receipt": chest_receipt,
        "season_chest_delivery": delivery,
        "tier_advanced": _tier_advanced_payload(
            player_id,
            f"reward:{tier}",
            tier_before,
            tier_after,
        ),
    }


@app.post("/profile/{player_id}/engagement/tiers/{tier}/premium/claim")
@persistent_operation
def claim_premium_season_tier_reward(
    player_id: str,
    tier: int,
    request: MetaOperationRequest | None = None,
    chest_delivery: str = "",
) -> dict:
    _uses_chest_mailbox(chest_delivery)
    # Share the purchase/refund lock and joined production transaction: no
    # chest or claim can race past an entitlement revocation.
    with _store_economy_transaction(player_id):
        try:
            return _claim_premium_season_tier_reward(player_id, tier, request, chest_delivery)
        except PremiumRecoveryError as exc:
            raise HTTPException(status_code=503, detail="Premium ödül kaydı tamamlanamadı; yeniden dene.") from exc


def _claim_premium_season_tier_reward(
    player_id: str, tier: int, request: MetaOperationRequest | None = None,
    chest_delivery: str = "",
) -> dict:
    use_mailbox = _uses_chest_mailbox(chest_delivery)
    engagement_request_id = request.request_id if request else None
    before_profile = player_profile_service.get_or_create(player_id)
    replayed = bool(
        engagement_request_id
        and engagement_request_id in before_profile.engagement_claim_receipts
    )
    try:
        profile = player_profile_service.claim_premium_season_tier(
            player_id,
            tier,
            request_id=engagement_request_id,
        )
    except PlayerProfileError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    reward = next(
        (item for item in SEASON_PREMIUM_REWARD_TRACK if int(item["tier"]) == tier),
        None,
    )
    historical = before_profile.engagement_claim_receipts.get(engagement_request_id, {}) if replayed else {}
    if historical:
        reward = historical
    reward_season = historical.get('season_id', profile.active_meta_season_id)
    chest_definition_ids = {
        "bronze": "field_3h",
        "silver": "circuit_8h",
        "gold": "core_24h",
        "diamond": "diamond_24h",
    }
    chest_receipts = []
    chest_deliveries = []
    if reward and reward.get("chest_tier"):
        nested_count = (historical.get('additional_chest_count', int(reward.get('chest_count', 0) or 0))
                        if historical else additional_chest_count(profile, tier, premium=True))
        for index in range(nested_count):
            chest_request_id = f"season-premium-tier:{profile.player_id}:{reward_season}:{tier}:{index}"
            if replayed:
                receipt = profile.chest_receipts.get(chest_request_id)
                if chest_delivery == "stock-v1" and not receipt:
                    chest_deliveries.append(meta_progression_service.stock_reward_chest(
                        profile, chest_definition_ids[str(reward["chest_tier"])],
                        f"season-premium-tier:{reward_season}:{tier}:{index}",
                        chest_request_id, origin=season_premium_origin(profile, tier, reward_season)))
            elif use_mailbox:
                award = (meta_progression_service.stock_reward_chest if chest_delivery == "stock-v1"
                         else meta_progression_service.deliver_reward_chest)
                chest_deliveries.append(award(
                    profile,
                    chest_definition_ids[str(reward["chest_tier"])],
                    f"season-premium-tier:{reward_season}:{tier}:{index}",
                    chest_request_id,
                    origin=season_premium_origin(profile, tier, reward_season),
                ))
                receipt = None
            else:
                # Keep v7's opening animation/receipt contract during rollout.
                premium_before = active_reward_snapshot(profile)
                receipt = meta_progression_service.award_instant_chest(
                    profile,
                    chest_definition_ids[str(reward["chest_tier"])],
                    f"season-premium-tier:{reward_season}:{tier}:{index}",
                    chest_request_id,
                )
                record_reward_delta(profile, f"tier:{tier}:chest:{index}", premium_before)
            if replayed and not receipt and chest_delivery != "stock-v1":
                chest_deliveries.append({"message_id": chest_request_id, "definition_id": chest_definition_ids[str(reward["chest_tier"])], "delivered": True})
            if receipt:
                chest_receipts.append(receipt)
    persist_player_data(player_id)
    view = profile.to_view()
    return {
        **view,
        "season_reward_receipt": (
            dict(profile.engagement_claim_receipts[engagement_request_id])
            if engagement_request_id
            and engagement_request_id in profile.engagement_claim_receipts
            else {**earned_season_reward(profile, tier, premium=True), 'kind': 'premium-tiers', 'tier': tier, 'season_id': reward_season}
        ),
        "season_chest_receipts": chest_receipts,
        "season_chest_deliveries": chest_deliveries,
    }


@app.put("/profile/{player_id}/display-name")
@persistent_operation
def update_profile_display_name(
    player_id: str,
    request: ProfileNameRequest,
) -> dict:
    with player_profile_service.name_lock:
        profile = _team_member_profile(player_id)
        previous_name = profile.display_name
        previous_changes = profile.display_name_changes
        try:
            profile = player_profile_service.set_display_name(player_id, request.display_name)
            persist_player_data(player_id)
        except (DisplayNameError, PlayerProfileError) as exc:
            profile.display_name = previous_name
            profile.display_name_changes = previous_changes
            raise HTTPException(
                status_code=409 if getattr(exc, "code", "") in {"taken", "limit_reached"} else 422,
                detail=str(exc),
            ) from exc
        except Exception:
            profile.display_name = previous_name
            profile.display_name_changes = previous_changes
            raise
        return profile.to_view()


@app.put("/profile/{player_id}/battle-pool")
@persistent_operation
def update_profile_battle_pool(
    player_id: str,
    request: ProfileBattlePoolRequest,
) -> dict:
    previous=set(player_profile_service.get_or_create(player_id).preferred_battle_pool_ids)
    try:
        profile = (
            player_profile_service
            .set_preferred_battle_pool(
                player_id,
                request.battle_pool_ids,
            )
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    persist_player_data(
        player_id
    )
    if previous!=set(profile.preferred_battle_pool_ids):
        defer_measurement(player_id,'journey_transition',{'step':'deck_changed','flow':'arena','opponent':'none'},identity='first-valid-deck-change')
    return profile.to_view()


@app.put("/profile/{player_id}/cosmetics")
@persistent_operation
def update_profile_cosmetics(
    player_id: str,
    request: ProfileCosmeticsRequest,
) -> dict:
    before=player_profile_service.get_or_create(player_id)
    previous=(before.selected_avatar_id,before.selected_avatar_frame_id,before.selected_battle_emoji_id,before.selected_profile_background_id)
    try:
        profile = player_profile_service.set_cosmetics(
            player_id,
            avatar_id=request.avatar_id,
            avatar_frame_id=request.avatar_frame_id,
            battle_emoji_id=request.battle_emoji_id,
            profile_background_id=request.profile_background_id,
        )
    except PlayerProfileError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    current=(profile.selected_avatar_id,profile.selected_avatar_frame_id,profile.selected_battle_emoji_id,profile.selected_profile_background_id)
    if previous!=current:defer_measurement(player_id,'cosmetic_equipped',{'scope':'player'})
    return profile.to_view()


@app.post("/profile/{player_id}/notifications/{section}/seen")
@persistent_operation
def mark_profile_notifications_seen(player_id: str, section: str) -> dict:
    try:
        profile = player_profile_service.mark_notifications_seen(
            player_id,
            section,
        )
    except PlayerProfileError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    persist_player_data(player_id)
    return profile.to_view()


@app.get("/profile/{player_id}/battle-pool-presets")
def list_battle_pool_presets(
    player_id:str,
)->dict:
    return {
        "player_id":player_id,
        "presets":
            battle_pool_preset_service
            .list(player_id),
    }


@app.put("/profile/{player_id}/battle-pool-presets")
@persistent_operation
def save_battle_pool_preset(
    player_id:str,
    request:BattlePoolPresetRequest,
)->dict:
    try:
        preset=(
            battle_pool_preset_service
            .save(
                player_id,
                name=request.name,
                module_definition_ids=
                    request.battle_pool_ids,
            )
        )
    except (
        BattlePoolPresetError,
        ValueError,
    ) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    return {
        "player_id":player_id,
        "preset":preset,
        "presets":
            battle_pool_preset_service
            .list(player_id),
    }


@app.patch("/profile/{player_id}/battle-pool-presets/rename")
@persistent_operation
def rename_battle_pool_preset(
    player_id:str,
    request:BattlePoolPresetRenameRequest,
)->dict:
    try:
        preset=(
            battle_pool_preset_service
            .rename(
                player_id,
                old_name=request.old_name,
                new_name=request.new_name,
            )
        )
    except (
        BattlePoolPresetError,
        ValueError,
    ) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    return {
        "player_id":player_id,
        "preset":preset,
        "presets":
            battle_pool_preset_service
            .list(player_id),
    }


@app.patch("/profile/{player_id}/battle-pool-presets/{preset_name}/meta")
@persistent_operation
def update_battle_pool_preset_meta(
    player_id:str,
    preset_name:str,
    request:BattlePoolPresetMetaRequest,
)->dict:
    try:
        preset=(
            battle_pool_preset_service
            .update_meta(
                player_id,
                name=preset_name,
                favorite=request.favorite,
                mark_used=request.mark_used,
            )
        )
    except (
        BattlePoolPresetError,
        ValueError,
    ) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    return {
        "player_id":player_id,
        "preset":preset,
        "presets":
            battle_pool_preset_service
            .list(player_id),
    }


@app.delete("/profile/{player_id}/battle-pool-presets/{preset_name}")
@persistent_operation
def delete_battle_pool_preset(
    player_id:str,
    preset_name:str,
)->dict:
    deleted=(
        battle_pool_preset_service
        .delete(
            player_id,
            preset_name,
        )
    )
    return {
        "player_id":player_id,
        "deleted":deleted,
        "presets":
            battle_pool_preset_service
            .list(player_id),
    }


@app.get("/game/module-catalog")
def game_module_catalog() -> dict:
    return build_module_catalog_view()


@app.get("/game/ai-archetypes")
def game_ai_archetypes() -> dict:
    return {
        "default": "balanced",
        "archetypes": [
            {
                "id": archetype.id,
                "name_tr": archetype.name_tr,
                "name_en": archetype.name_en,
                "description_tr": archetype.description_tr,
                "description_en": archetype.description_en,
                "battle_pool_ids": list(archetype.battle_pool_ids),
                "expansion_module_ids": list(archetype.expansion_module_ids),
            }
            for archetype in (get_ai_archetype(item_id) for item_id in AI_ARCHETYPE_IDS)
        ],
    }


@app.get("/identity")
def gridshard_identity() -> dict:
    return {
        "name":"GRIDSHARD",
        "tagline_tr":
            "Devreni kur. Stratejini konuştur.",
        "tagline_en":
            "Build your circuit. Make your strategy count.",
        "identity_version":
            VERSION,
        "palette":{
            "void_navy":"#07142B",
            "reactor_blue":"#0D2342",
            "alloy_navy":"#12305A",
            "circuit_steel":"#2F5B88",
            "arc_cyan":"#48F4E0",
            "plasma_cyan":"#82FFF1",
            "reactor_gold":"#FFD56A",
            "ion_green":"#9AF27A",
            "charge_amber":"#FFB84D",
            "overload_red":"#FF647C",
            "interference_violet":"#B87CFF",
            "ice_white":"#F5FAFF",
            "signal_gray":"#B9CEE6",
        },
    }


@app.get("/health")
async def health(response: Response = None) -> dict:
    if response is not None:
        response.headers["Cache-Control"] = "no-store"
    player_persistence, telemetry_persistence = await asyncio.gather(
        asyncio.to_thread(player_data_persistence_health),
        asyncio.to_thread(telemetry_persistence_health),
    )
    runtime_health = await runtime_coordinator.health()
    if RUNTIME_STRICT:
        # Public readiness is not a database diagnostic endpoint. Exceptions
        # can carry hostnames, paths and connection parameters.
        player_persistence = {key: player_persistence[key] for key in ("ready", "state", "backend") if key in player_persistence}
        telemetry_persistence = {key: telemetry_persistence[key] for key in ("ready", "state", "backend") if key in telemetry_persistence}
        runtime_health = {key: runtime_health[key] for key in ("ready", "state", "backend", "worker_lease_ready", "latency_ms") if key in runtime_health}
    ready = bool(player_persistence["ready"]) and bool(telemetry_persistence["ready"])
    if RUNTIME_STRICT:
        ready = ready and bool(runtime_health["ready"]) and bool(postgres_worker_guard and postgres_worker_guard.held)

    payload = {
        "status": "ok" if ready else "degraded",
        **health_release_fields(VERSION),
        "pvp_protocol_version": PVP_PROTOCOL_VERSION,
        "combat_ruleset": "modules_v7",
        # Explicit rollout signal: a client must never silently downgrade a
        # closed-inventory season chest into the legacy instant-open protocol.
        "season_chest_delivery_protocols": ["inbox-v1", "stock-v1"],
        "persistence": {
            "player_data":
                player_persistence,
            "telemetry":
                telemetry_persistence,
        },
        "runtime": {
            "mode": RUNTIME_MODE,
            "redis": runtime_health,
            "matchmaking": {
                "backend": (
                    "redis"
                    if runtime_coordinator.redis is not None
                    else "memory"
                ),
                "instance_id": MATCHMAKING_INSTANCE_ID,
                "websocket_routing_configured": bool(
                    MATCHMAKING_PUBLIC_WS_BASE_URL
                ),
            },
            "database_backend": (
                "postgresql" if postgres_pool is not None else "json"
            ),
            "active_pvp_sessions": len(pvp_service.active_session_ids()),
            "active_websockets": sum(
                1
                for connection in pvp_websocket_adapter.registry.connections.values()
                if connection.connected
            ),
        },
        "store_reconciliation": {
            "enabled": bool(STORE_RECONCILE_INTERVAL_SECONDS) and store_reconciler.enabled(),
            "interval_seconds": STORE_RECONCILE_INTERVAL_SECONDS,
            "last_runs": store_reconciler.last_runs(),
        },
    }
    if RUNTIME_STRICT and not ready:
        return JSONResponse(status_code=503, content=payload, headers={"Cache-Control": "no-store"})
    return payload


def _local_ai_battle_pool(
    archetype_id: str = "balanced",
) -> tuple[str, ...]:
    return get_ai_archetype(archetype_id).battle_pool_ids


def _local_player_initial_modules(
    battle_pool_ids: list[str],
    selected_definition_ids: list[str] | tuple[str, ...] | None = None,
) -> tuple[InitialModulePlacement, ...]:
    return (InitialModulePlacement(instance_id="core-1", definition_id="core", x=2, y=1),)


def _local_ai_initial_modules(
    ai_player_id: str,
    archetype_id: str = "balanced",
) -> tuple[InitialModulePlacement, ...]:
    return (InitialModulePlacement(instance_id=f"{ai_player_id}-core", definition_id="core", x=2, y=1),)


def _local_ai_snapshot_envelope(
    session_id: str,
    player_id: str,
    cursor: int = 0,
) -> dict:
    snapshot = pvp_service.snapshot(
        session_id,
        player_id,
    )
    event_page = pvp_service.events_since(
        session_id,
        player_id,
        cursor,
    )
    session = pvp_service.get_session(session_id)
    if isinstance(session.engine, BreakpointBattle):
        snapshot['breakpoint'] = session.engine.view()
        if snapshot['status'] == 'finished' and not snapshot['result_delivery_pending'] and session.engine.state.season_id:
            snapshot['event_reward'] = breakpoint_event.reward_for_battle(_team_member_profile(player_id), session_id)
    if isinstance(session.engine, EightDeploymentsBattle):
        snapshot['eight_deployments'] = session.engine.view()
        if snapshot['status'] == 'finished' and not snapshot['result_delivery_pending']:
            snapshot['event_reward'] = eight_deployments_event.reward_for_battle(_team_member_profile(player_id), session_id)
    if isinstance(session.engine, LockTrialBattle):
        snapshot['lock_trial'] = session.engine.view()
        if snapshot['status'] == 'finished' and not snapshot['result_delivery_pending']:
            snapshot['event_reward'] = lock_trial_event.reward_for_battle(_team_member_profile(player_id), session_id)
    if isinstance(session.engine, BraceTrialBattle):
        snapshot['brace_trial'] = session.engine.view()
        if snapshot['status'] == 'finished' and not snapshot['result_delivery_pending']:
            snapshot['event_reward'] = brace_trial_event.reward_for_battle(_team_member_profile(player_id), session_id)
    if snapshot['match_type'] in _SEASON12_FIXED_EVENTS:
        event = _SEASON12_FIXED_EVENTS[snapshot['match_type']]
        snapshot[event.MATCH_TYPE] = session.engine.view()
        if snapshot['status'] == 'finished' and not snapshot['result_delivery_pending']:
            snapshot['event_reward'] = event.reward_for_battle(_team_member_profile(player_id), session_id)
    if isinstance(session.engine, SignalLineBattle):
        snapshot['signal_line'] = session.engine.view()
        if snapshot['status'] == 'finished' and not snapshot['result_delivery_pending']:
            snapshot['event_reward'] = signal_line_event.reward_for_battle(_team_member_profile(player_id), session_id)
    if isinstance(session.engine, GateDefenseBattle):
        run = session.engine
        for side, player in snapshot['players'].items():
            for module in player['modules']:
                if module['definition_id'] != 'core':
                    module['level'] = merge_level(run.state.players[side].modules[module['instance_id']])
        snapshot['gate_defense'] = run.view()
        if snapshot['status'] == 'finished' and not snapshot['result_delivery_pending']:
            snapshot['event_reward'] = gate_defense_event.reward_for_battle(_team_member_profile(player_id), session_id)
    if (snapshot['match_type'] == random_deck_event.MATCH_TYPE and snapshot['status'] == 'finished'
            and not snapshot['result_delivery_pending'] and snapshot['winner_player_id'] == player_id):
        snapshot['event_reward'] = random_deck_event.receipt_for(player_profile_service.get_or_create(player_id), session_id)
    if (snapshot['match_type'] == mirror_circuit_event.MATCH_TYPE and snapshot['status'] == 'finished'
            and not snapshot['result_delivery_pending'] and snapshot['winner_player_id'] == player_id):
        profile = player_profile_service.get_or_create(player_id)
        snapshot['mirror_reward'] = mirror_circuit_event.reward_for_battle(profile, session_id)
    if (snapshot['match_type'] == current_storm_event.MATCH_TYPE and snapshot['status'] == 'finished'
            and not snapshot['result_delivery_pending'] and snapshot['winner_player_id'] == player_id):
        profile = player_profile_service.get_or_create(player_id)
        snapshot['storm_reward'] = current_storm_event.reward_for_battle(profile, session_id)
    if (snapshot['match_type'] == pve_expedition.MATCH_TYPE and snapshot['status'] == 'finished'
            and not snapshot['result_delivery_pending']):
        profile = player_profile_service.get_or_create(player_id)
        current = profile.pve_expedition_state.get('run') or {}
        result = current.get('last_result')
        if result and result['battle_id'] == session_id:
            snapshot['expedition_result'] = result.copy()
    ai_player_id = next(iter(sorted(session.ai_player_ids)), None)
    archetype = get_ai_archetype(
        session.ai_archetypes.get(ai_player_id, "balanced")
        if ai_player_id is not None
        else "balanced"
    )
    return {
        "session_id": session_id,
        "authority": "server_battle_engine",
        "ai_archetype": archetype.id,
        "ai_archetype_name_tr": archetype.name_tr,
        "ai_archetype_name_en": archetype.name_en,
        "ai_archetype_description_tr": archetype.description_tr,
        "snapshot": snapshot,
        "events": event_page["events"],
        "event_cursor": event_page["cursor"],
    }


FIRST_MATCH_AI_FIRST_DECISION_MS = 15_000
FIRST_MATCH_AI_DECISION_DELAY_MS = 3_500
FIRST_MATCH_AI_MISTAKE_RATE = 0.35


def _create_matchmaking_ai_session(
    pair,
    *,
    background_tasks: BackgroundTasks | None = None,
    bot_override: dict | None = None,
    match_type_override: str | None = None,
    ranked_eligible_override: bool | None = None,
    tutorial: bool = False,
) -> None:
    """İnsan kuyruğu zaman aşımında normal PvP protokolüne AI slotu ekler."""
    try:
        pvp_service.get_session(pair.match_id)
        return
    except PvPSessionError:
        pass

    from .arena_canon import select_bot
    from .game.ai_archetypes import BOT_ARCHETYPE_IDS

    profile = player_profile_service.get_or_create(pair.player_a_id)
    bot = dict(bot_override or select_bot(profile.rating, pair.match_id))
    bot.setdefault("match_rating", int(bot.get("rating", profile.rating)))
    played_before = (
        player_statistics_service.get_or_create(pair.player_a_id).total_matches > 0
    )
    # İlk oyun deneyimini Ayarlar'dan yeniden başlatan oyuncunun savaşı eğitim
    # maçıdır: ilk savaş gibi yönetilir ama hesaba işlenmez (kupa, ödül ve
    # istatistik yok; bkz. match_accounting).
    training = bool(tutorial) and match_type_override is None and played_before
    match_type = str(
        match_type_override
        or (TUTORIAL_TRAINING_MATCH_TYPE if training else "arena_ai")
    )
    # İlk maç eğitimi (Beta.72 tur 11): hiç maç bitirmemiş oyuncunun AI rakibi
    # ilk hamlesini 15 sn sonra yapar, daha seyrek karar verir, daha sık hata
    # yapar ve "Dengeli" oynar; oyuncu eğitim ipuçlarını savaş sürerken okur.
    # Kupa ve ödül kuralları değişmez. Eğitim maçında da rakip aynı yumuşaklıkta
    # oynar: yönetmen çekilirse (deste eğitime uymuyorsa) savaş kolay kalır.
    team_supply = pair.match_id.startswith(TEAM_SUPPLY_MATCH_PREFIX)
    first_match = match_type == "arena_ai" and not played_before and not team_supply
    softened = first_match or training
    # İlk oyun deneyimi: istemci istediyse ilk maç ve eğitim maçı sahne sahne
    # yönetilir. Betiğin rakibe kurduğu kartlar rakip destesinde bulunmalıdır.
    directed = (
        bool(tutorial) and softened and int(tutorial) >= TUTORIAL_SCRIPT_VERSION
    )
    if directed:
        bot.update(
            battle_pool_ids=list(TUTORIAL_ENEMY_DECK),
            core_type="core_resonance",
        )
    if softened:
        bot.update(
            archetype_tr="Dengeli",
            decision_delay_ms=max(
                int(bot.get("decision_delay_ms") or 0),
                FIRST_MATCH_AI_DECISION_DELAY_MS,
            ),
            mistake_rate=max(
                float(bot.get("mistake_rate") or 0),
                FIRST_MATCH_AI_MISTAKE_RATE,
            ),
        )
    if team_supply:
        bot["opening_mistake_rate"] = 0
    ranked_eligible = (
        bool(ranked_eligible_override)
        if ranked_eligible_override is not None
        else match_type == "arena_ai"
    )

    pvp_service.create_session(
        pair.match_id,
        setup_required=True,
        auto_start_when_ready=True,
        match_type=match_type,
        season_id=season_descriptor(player_profile_service.now())["id"],
        ranked_eligible=ranked_eligible,
        normalized=False,
    )
    pvp_service.join(
        pair.match_id,
        pair.player_a_id,
        display_name=player_profile_service.get_or_create(pair.player_a_id).display_name,
    )
    pvp_service.join(pair.match_id, pair.player_b_id, display_name=bot["display_name"])
    session = pvp_service.get_session(pair.match_id)
    session.engine.state.player_match_ratings[pair.player_b_id] = bot["match_rating"]
    session.engine.state.players[pair.player_b_id].core_type = bot["core_type"]
    # Resolve progression only when both final battle decks are ready.
    session.ai_level_reference_player_ids[pair.player_b_id] = pair.player_a_id
    # Eşleştirme oturumundaki rakip slotu her maçta yeniden üretilir. Günlük
    # meta tohumunu bu geçici slotla değil, kanonik bot kimliğiyle kurarak aynı
    # AI oyuncunun UTC günü boyunca aynı metayı kullanmasını sağla.
    ai_meta_seed = str(bot.get("id") or pair.player_b_id)
    session.engine.state.player_daily_meta_ids[pair.player_b_id] = daily_meta_for_seed(
        ai_meta_seed
    ).get("id", "")
    session.ai_profile_options[pair.player_b_id] = bot
    attach_player_progression_to_session(pair.match_id, pair.player_a_id)
    if directed:
        session.tutorial = TutorialDirector(session, pair.player_a_id, pair.player_b_id)

    ai_archetype = get_ai_archetype(BOT_ARCHETYPE_IDS[bot["archetype_tr"]])
    ai_pool = tuple(bot["battle_pool_ids"])
    pvp_service.submit_setup(
        pair.match_id,
        pair.player_b_id,
        PvPSetupPayload(
            battle_pool_ids=ai_pool,
            initial_modules=_local_ai_initial_modules(
                pair.player_b_id,
                ai_archetype.id,
            ),
        ),
    )
    pvp_service.set_ready(pair.match_id, pair.player_b_id, True)
    pvp_service.mark_ai_player(
        pair.match_id,
        pair.player_b_id,
        archetype_id=ai_archetype.id,
        first_decision_at_ms=FIRST_MATCH_AI_FIRST_DECISION_MS if softened else 0,
    )

    telemetry_call = {
        "event_id": f"server:{pair.match_id}:matchmaking_ai_fallback:{pair.player_a_id}",
        "event_type": "matchmaking_matched",
        "player_id": pair.player_a_id,
        "session_id": pair.match_id,
        "metadata": {
            "rating_difference": abs(int(bot["match_rating"]) - profile.rating),
            "opponent_type": "ai",
            "fallback_after_seconds": 0 if MATCHMAKING_AI_ONLY else MATCHMAKING_AI_FALLBACK_SECONDS,
            "ai_archetype": ai_archetype.id,
        },
    }
    if background_tasks is not None:
        background_tasks.add_task(telemetry_service.record_now, **telemetry_call)
    else:
        telemetry_service.record_now(**telemetry_call)


@persistent_operation
def _reserve_expedition_battle(player_id, request, battle_id):
    profile, _ = _expedition_profile(player_id)
    try:
        return pve_expedition.open_battle(profile, request.run_id, request.node_id, pvp_service,
                                         persist=lambda: persist_player_data(player_id), new_battle_id=battle_id)
    except (pve_expedition.ExpeditionError, PvPSessionError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


def _open_expedition_battle(player_id, request):
    battle_id = pve_expedition.SESSION_PREFIX + uuid4().hex
    try:
        return _reserve_expedition_battle(player_id, request, battle_id)
    except BaseException:
        # An outer transaction failure must release a newly allocated battle.
        # Resumed battles retain their original ID and are left in place.
        pvp_service.delete_session(battle_id)
        raise


def _current_storm_preview_enabled() -> bool:
    return not RUNTIME_STRICT and os.environ.get("GRIDSHARD_CURRENT_STORM_PREVIEW") == "1"


def _mirror_circuit_preview_enabled() -> bool:
    return not RUNTIME_STRICT and os.environ.get('GRIDSHARD_MIRROR_CIRCUIT_PREVIEW') == '1'


def _breakpoint_preview_enabled() -> bool:
    return not RUNTIME_STRICT and os.environ.get('GRIDSHARD_BREAKPOINT_PREVIEW') == '1'


def _running_fixed_local_event(player_id, match_type):
    return next((session for session in list(pvp_service._sessions.values())
                 if session.engine.state.match_type == match_type
                 and session.engine.state.account_player_ids == (player_id,)
                 and session.engine.state.status == BattleStatus.RUNNING), None)


@app.get('/local-ai/breakpoint/')
@persistent_operation
def get_breakpoint(player_id: str):
    period = breakpoint_event.open_period(player_profile_service.now())
    running = _running_fixed_local_event(player_id, breakpoint_event.MATCH_TYPE)
    admitted = running.engine.state.season_id if running else period
    return {**breakpoint_event.reward_status(_team_member_profile(player_id), admitted),
            'available': bool(running or (player_features_eligible(player_id) and (period or _breakpoint_preview_enabled()))),
            'can_resume': running is not None,
            'preview': not admitted and _breakpoint_preview_enabled()}


@app.get('/local-ai/eight-deployments/')
@persistent_operation
def get_eight_deployments(player_id: str):
    running = _running_fixed_local_event(player_id, eight_deployments_event.MATCH_TYPE)
    period = running.engine.state.season_id if running else eight_deployments_event.open_period(player_profile_service.now())
    profile = _team_member_profile(player_id)
    return {'available': bool(running or (period and player_features_eligible(player_id))), 'can_resume': bool(running),
            'deck': EIGHT_DECK, 'defenders': list(dict.fromkeys(
                definition for definition, _, _ in EIGHT_FORMATIONS.get(period, ())
            )),
            'rewards': eight_deployments_event.reward_status(profile, period)}


@app.get('/local-ai/lock-trial/')
@persistent_operation
def get_lock_trial(player_id: str):
    running = _running_fixed_local_event(player_id, lock_trial_event.MATCH_TYPE)
    period = lock_trial_event.open_period(player_profile_service.now())
    return {'available': bool(running or (period and player_features_eligible(player_id))),
            'can_resume': bool(running), 'deck': LOCK_TRIAL_DECK,
            'reward': lock_trial_event.reward_status(_team_member_profile(player_id))}


@app.get('/local-ai/brace-trial/')
@persistent_operation
def get_brace_trial(player_id: str):
    running = _running_fixed_local_event(player_id, brace_trial_event.MATCH_TYPE)
    period = brace_trial_event.open_period(player_profile_service.now())
    return {'available': bool(running or (period and player_features_eligible(player_id))),
            'can_resume': bool(running), 'deck': BRACE_TRIAL_DECK,
            'reward': brace_trial_event.reward_status(_team_member_profile(player_id))}


@app.get('/local-ai/signal-line/')
@persistent_operation
def get_signal_line(player_id: str):
    running = _running_fixed_local_event(player_id, signal_line_event.MATCH_TYPE)
    period = running.engine.state.season_id if running else signal_line_event.open_period(player_profile_service.now())
    return {'available': bool(running or (period and player_features_eligible(player_id))),
            'can_resume': bool(running), 'deck': SIGNAL_LINE_DECK,
            'fast_limit_seconds': signal_line_event.FAST_LIMIT_MS // 1000,
            'rewards': signal_line_event.reward_status(_team_member_profile(player_id), period)}


@app.get('/local-ai/countershot-trial/')
@persistent_operation
def get_countershot_trial(player_id: str):
    running = _running_fixed_local_event(player_id, countershot_trial_event.MATCH_TYPE)
    period = countershot_trial_event.open_period(player_profile_service.now())
    return {'available': bool(running or (period and player_features_eligible(player_id))),
            'can_resume': bool(running), 'deck': COUNTERSHOT_TRIAL_DECK,
            'reward': countershot_trial_event.reward_status(_team_member_profile(player_id))}


@app.get('/local-ai/deck-relay/')
@persistent_operation
def get_deck_relay(player_id: str):
    moment = player_profile_service.now()
    profile = _team_member_profile(player_id)
    running = _running_fixed_local_event(player_id, deck_relay_event.MATCH_TYPE)
    pending = deck_relay_event.continuation(profile, moment)
    return {'available': bool(running or pending or (deck_relay_event.open_period(moment)
                                                     and player_features_eligible(player_id))),
            'can_resume': bool(running), 'pending': pending, 'decks': RELAY_DECKS,
            'rewards': deck_relay_event.reward_status(profile)}


async def _open_deck_relay(owner, deck):
    running = _running_fixed_local_event(owner, deck_relay_event.MATCH_TYPE)
    if running:
        return _local_ai_snapshot_envelope(running.session_id, owner)
    pending = get_deck_relay(owner)['pending']
    if pending and (deck == 'resume' or deck == pending['deck_id']):
        raise HTTPException(status_code=409, detail='İkinci etap için farklı bir hazır deste seçin.')
    if not pending and deck == 'resume':
        raise HTTPException(status_code=409, detail='Devam edilebilecek bir koşu yok.')
    if pending and deck not in RELAY_DECKS:
        raise HTTPException(status_code=422, detail='İkinci etap için hazır deste seçin.')
    def battle_type(**kwargs):
        return DeckRelayBattle(**kwargs, deck_id=deck, stage=2 if pending else 1,
                               first_won=pending['won'] if pending else None,
                               first_battle_id=pending['battle_id'] if pending else None)
    return await _open_fixed_local_event(owner, deck_relay_event, battle_type,
                                         admitted=deck_relay_event.SEASON_ID if pending else None)


async def _open_fixed_local_event(owner, event, battle_type, *, preview=False, admitted=None):
    current = _running_fixed_local_event(owner, event.MATCH_TYPE)
    if current:
        return _local_ai_snapshot_envelope(current.session_id, owner)
    period = admitted or event.open_period(player_profile_service.now())
    if not player_features_eligible(owner) or not (period or preview):
        raise HTTPException(status_code=404, detail='Etkinlik katılımı kapalı.')
    session_id = f'{event.SESSION_PREFIX}{period or "preview"}_{uuid4()}'
    try:
        session = pvp_service.create_session(session_id, match_type=event.MATCH_TYPE, ranked_eligible=False)
        session.polling_only = True
        if event is deck_relay_event:
            session.idle_pause_seconds = 3
            session.disconnected_ttl_seconds = event.RESUME_WINDOW.total_seconds()
        battle = battle_type(battle_id=session_id, player_id=owner, season_id=period or '')
        session.engine = battle
        pvp_service.join(session_id, owner, display_name=player_profile_service.get_or_create(owner).display_name)
        defender, = (side for side in battle.state.players if side != owner)
        pvp_service.join(session_id, defender, display_name='Savunma Hattı')
        battle.state.account_player_ids = (owner,)
        await pvp_tick_runner.ensure_started(session_id)
        return _local_ai_snapshot_envelope(session_id, owner)
    except BaseException:
        await pvp_tick_runner.discard_session(session_id)
        raise


@app.get("/local-ai/current-storm-preview")
def current_storm_preview() -> dict:
    return {"available": _current_storm_preview_enabled()}


def _running_gate_defense(player_id):
    return next((session for session in list(pvp_service._sessions.values())
                 if session.engine.state.match_type == gate_defense_event.MATCH_TYPE
                 and session.engine.state.account_player_ids == (player_id,)
                 and session.engine.state.status == BattleStatus.RUNNING), None)


def _gate_session(session_id, player_id):
    try:
        session = pvp_service.get_session(session_id)
    except PvPSessionError as exc:
        raise HTTPException(status_code=404, detail='Kapı Savunması koşusu bulunamadı.') from exc
    if not isinstance(session.engine, GateDefenseBattle) or session.engine.state.account_player_ids != (player_id,):
        raise HTTPException(status_code=404, detail='Kapı Savunması koşusu bulunamadı.')
    return session


@app.get('/local-ai/gate-defense/')
@persistent_operation
def get_gate_defense(player_id: str):
    moment = player_profile_service.now()
    period = gate_defense_event.open_period(moment)
    profile = _team_member_profile(player_id)
    available = bool(period and player_features_eligible(player_id))
    running = _running_gate_defense(player_id)
    return {**gate_defense_event.view(profile, period),
            'available': available,
            'can_resume': running is not None,
            'running_daily': bool(running and running.engine.daily_day),
            'daily': {**gate_daily.view(team_service, player_id, moment, available=available),
                      'ranked_eligible': competition_eligible(player_id)}}


def _prepare_daily_gate_pool(day, available):
    with PERSISTENT_STATE.lock, _persistent_operation():
        return gate_daily.prepare(team_service, day, available)


@app.post('/local-ai/gate-defense/sessions')
async def start_gate_defense(request: LocalAiBattleStartRequest):
    from .arena_canon import ARENA_MINIMUM_RATING_BY_INDEX, unlocked_module_ids

    owner = request.player_id
    current = _running_gate_defense(owner)
    if current and request.gate_daily is not None and bool(current.engine.daily_day) != request.gate_daily:
        raise HTTPException(status_code=409, detail='Önce açık Kapı Savunması koşunu tamamla.')
    if current:
        return _local_ai_snapshot_envelope(current.session_id, owner)
    moment = player_profile_service.now()
    period = gate_defense_event.open_period(moment)
    if not period or not player_features_eligible(owner):
        raise HTTPException(status_code=404, detail='Kapı Savunması katılımı kapalı.')
    available = unlocked_module_ids(max(ARENA_MINIMUM_RATING_BY_INDEX.values()), moment=moment)
    day = gate_daily.day_key(moment) if request.gate_daily else None
    if day:
        available = await asyncio.to_thread(_prepare_daily_gate_pool, day, available)
        current = _running_gate_defense(owner)
        if current:
            if not current.engine.daily_day:
                raise HTTPException(status_code=409, detail='Önce açık Kapı Savunması koşunu tamamla.')
            return _local_ai_snapshot_envelope(current.session_id, owner)
        refreshed = player_profile_service.now()
        if gate_daily.day_key(refreshed) != day or gate_defense_event.open_period(refreshed) != period:
            raise HTTPException(status_code=409, detail='Günün Koşusu yenilendi. Tekrar giriş yap.')
    scope = f'{period}:daily:{day}' if day else period
    session_id = f'{gate_defense_event.SESSION_PREFIX}{scope}_{uuid4()}'
    try:
        session = pvp_service.create_session(session_id, match_type=gate_defense_event.MATCH_TYPE,
                                             season_id=period, ranked_eligible=False)
        session.polling_only = True
        session.engine = GateDefenseBattle(available, battle_id=session_id, player_id=owner, season_id=period,
                                           daily_day=day, moment=moment)
        pvp_service.join(session_id, owner)
        pvp_service.join(session_id, GATE_DEFENSE, display_name='Kapı Savunması')
        session.engine.state.account_player_ids = (owner,)
        await pvp_tick_runner.ensure_started(session_id)
        return _local_ai_snapshot_envelope(session_id, owner)
    except BaseException:
        await pvp_tick_runner.discard_session(session_id)
        raise


@app.get('/local-ai/gate-defense/sessions/{session_id}/snapshot')
async def gate_defense_snapshot(session_id: str, request: Request, player_id: str = '', cursor: int = Query(0, ge=0)):
    owner = player_id or getattr(request.state, 'authenticated_player_id', '')
    _gate_session(session_id, owner)
    return _local_ai_snapshot_envelope(session_id, owner, cursor)


@app.post('/local-ai/gate-defense/sessions/{session_id}/commands')
async def gate_defense_command(session_id: str, request: LocalAiBattleCommandRequest):
    run = _gate_session(session_id, request.player_id).engine
    if run.state.status != BattleStatus.RUNNING:
        raise HTTPException(status_code=409, detail='Kapı Savunması koşusu tamamlandı.')
    payload = request.payload
    try:
        if request.kind == 'gate_boost':
            if payload.get('level') != run.boost_level:
                raise ValueError('Güçlendirme seçimi güncel değil.')
            run.choose_boost(payload.get('boost'))
        elif request.kind == 'gate_remove':
            run.remove_module(str(payload.get('instance_id', '')))
        elif request.kind == 'gate_merge':
            run.merge_modules(str(payload.get('first_id', '')), str(payload.get('second_id', '')),
                              expected_level=payload.get('level'))
        elif request.kind == 'gate_merge_from_shelf':
            run.merge_from_shelf(str(payload.get('target_id', '')), str(payload.get('definition_id', '')),
                                 expected_level=payload.get('level'))
        elif request.kind == 'forfeit_battle' or not run.offers:
            pvp_service.submit_local_command(session_id, request.player_id,
                BattleCommand(request.player_id, request.kind, payload), request.request_id)
            if request.kind == 'forfeit_battle':
                run.boost_level = None
        else:
            raise ValueError('Önce bir güçlendirme seç.')
    except (PvPSessionError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {'accepted': True}


@app.delete('/local-ai/gate-defense/sessions/{session_id}')
async def leave_gate_defense(session_id: str, player_id: str = Query(min_length=1)):
    _gate_session(session_id, player_id)
    # The next entry resumes the same run after a temporary disconnect.
    return {'closed': True}


@app.post("/local-ai/sessions")
async def create_local_ai_session(
    request: LocalAiBattleStartRequest,
) -> dict:
    mirror = request.mirror_circuit
    selected_modes = (request.random_deck, request.deck_lab, request.expedition is not None,
                      request.current_storm, mirror, request.breakpoint, request.eight_deployments, request.lock_trial,
                      request.brace_trial, request.signal_line, request.countershot_trial, request.deck_relay is not None)
    if sum(selected_modes) > 1:
        raise HTTPException(status_code=422, detail='Bir etkinlik türü seçin.')
    if request.breakpoint:
        return await _open_fixed_local_event(request.player_id, breakpoint_event, BreakpointBattle,
                                             preview=_breakpoint_preview_enabled())
    if request.eight_deployments:
        return await _open_fixed_local_event(request.player_id, eight_deployments_event, EightDeploymentsBattle)
    if request.lock_trial:
        return await _open_fixed_local_event(request.player_id, lock_trial_event, LockTrialBattle)
    if request.brace_trial:
        return await _open_fixed_local_event(request.player_id, brace_trial_event, BraceTrialBattle)
    if request.countershot_trial:
        return await _open_fixed_local_event(request.player_id, countershot_trial_event, CountershotTrial)
    if request.deck_relay is not None:
        return await _open_deck_relay(request.player_id, request.deck_relay)
    if request.signal_line:
        return await _open_fixed_local_event(request.player_id, signal_line_event, SignalLineBattle)
    storm = request.current_storm
    if request.expedition is not None:
        session = await asyncio.to_thread(_open_expedition_battle, request.player_id, request.expedition)
        await pvp_tick_runner.ensure_started(session.session_id)
        return _local_ai_snapshot_envelope(session.session_id, request.player_id)
    event = request.random_deck
    moment = player_profile_service.now().astimezone(timezone.utc) if event or storm or mirror else None
    mirror_period = mirror_circuit_event.open_period(moment) if mirror else None
    if mirror and not mirror_period and not _mirror_circuit_preview_enabled():
        raise HTTPException(status_code=404, detail='Ayna Devre etkinliği kapalı.')
    live_storm = storm and current_storm_event.available(moment)
    if storm and not live_storm and not _current_storm_preview_enabled():
        raise HTTPException(status_code=404, detail='Akım Fırtınası etkinliği kapalı.')
    if event and (not _s3_activity_enabled() or not random_deck_event.available(moment, scheduled=RUNTIME_STRICT)):
        raise HTTPException(status_code=404, detail='Rastgele Deste etkinliği kapalı.')
    if request.deck_lab or live_storm:
        if request.deck_lab and not _s3_activity_enabled():
            raise HTTPException(status_code=404, detail='Deste denemesi henüz açık değil.')
        profile = _team_member_profile(request.player_id)
        from .arena_canon import unlocked_module_ids
        unlocked = unlocked_module_ids(max(profile.rating, profile.highest_rating), profile.legacy_module_unlocks)
        if not set(request.battle_pool_ids) <= set(unlocked):
            raise HTTPException(status_code=422, detail='Bu savaşta yalnız açık modüller kullanılabilir.')
    session_id = f"{random_deck_event.SESSION_PREFIX}{moment.date()}_{uuid4()}" if event else f"local-ai-{uuid4()}"
    if live_storm:
        session_id = f"{current_storm_event.SESSION_PREFIX}{moment.date()}_{uuid4()}"
    if mirror_period:
        session_id = f'{mirror_circuit_event.SESSION_PREFIX}{mirror_period}_{uuid4()}'
    ai_player_id = f"{session_id}-opponent"
    practice = request.deck_lab or event or storm or mirror
    match_type = random_deck_event.MATCH_TYPE if event else "local_test"
    if storm:
        match_type = current_storm.MATCH_TYPE
    if mirror:
        match_type = mirror_circuit_event.MATCH_TYPE
    try:
        ai_archetype_id = 'balanced' if practice else normalize_ai_archetype_id(request.ai_archetype)
        deck = random_deck_event.draw_deck(moment) if event or mirror else request.battle_pool_ids
        pvp_service.create_session(
            session_id,
            setup_required=True,
            auto_start_when_ready=False,
            match_type=match_type,
            season_id=mirror_period or season_descriptor(moment)["id"],
            ranked_eligible=False,
            normalized=True,
        )
        pvp_service.join(
            session_id,
            request.player_id,
            display_name=player_profile_service.get_or_create(request.player_id).display_name,
        )
        pvp_service.join(
            session_id,
            ai_player_id,
            display_name="Fırtına" if storm else None,
        )
        if not practice:
            attach_player_progression_to_session(session_id, request.player_id)
        session = pvp_service.get_session(session_id)
        if live_storm:
            team_shared_goal.admit(team_service, session.engine.state, request.player_id, moment)
        # Yerel AI slotu UUID içerdiği için doğrudan kullanılırsa her maçta
        # farklı meta üretir. Arşetip günlük rakip kimliği olarak davranır.
        if not practice:
            session.engine.state.player_daily_meta_ids[ai_player_id] = daily_meta_for_seed(
                f"local-ai-archetype:{ai_archetype_id}"
            ).get("id", "")
        pvp_service.submit_setup(
            session_id,
            request.player_id,
            PvPSetupPayload(
                battle_pool_ids=tuple(
                    deck
                ),
                initial_modules=(
                    tuple(
                        InitialModulePlacement(
                            instance_id=item.instance_id,
                            definition_id=item.definition_id,
                            x=item.x,
                            y=item.y,
                        )
                        for item in request.initial_modules
                    )
                    if request.initial_modules and not practice
                    else _local_player_initial_modules(deck)
                ),
            ),
        )
        if mirror:
            ai_pool = deck
        elif event:
            ai_pool = random_deck_event.draw_deck(moment)
        else:
            ai_pool = _local_ai_battle_pool(ai_archetype_id)
        pvp_service.submit_setup(
            session_id,
            ai_player_id,
            PvPSetupPayload(
                battle_pool_ids=ai_pool,
                initial_modules=(
                    _local_ai_initial_modules(
                        ai_player_id,
                        ai_archetype_id,
                    )
                ),
            ),
        )
        pvp_service.set_ready(
            session_id,
            request.player_id,
            True,
        )
        pvp_service.set_ready(
            session_id,
            ai_player_id,
            True,
        )
        pvp_service.mark_ai_player(
            session_id,
            ai_player_id,
            archetype_id=ai_archetype_id,
        )
        pvp_service.start(session_id)
        await pvp_tick_runner.ensure_started(
            session_id
        )
        return _local_ai_snapshot_envelope(
            session_id,
            request.player_id,
        )
    except BaseException as exc:
        # Registration and even runner startup can precede a failed response.
        await pvp_tick_runner.discard_session(session_id)
        if isinstance(exc, (PvPSessionError, ValueError)):
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        raise


LOCAL_AI_MATCH_TYPES = frozenset({
    "local_test", random_deck_event.MATCH_TYPE, pve_expedition.MATCH_TYPE, current_storm.MATCH_TYPE,
    mirror_circuit_event.MATCH_TYPE, breakpoint_event.MATCH_TYPE, eight_deployments_event.MATCH_TYPE, lock_trial_event.MATCH_TYPE,
    brace_trial_event.MATCH_TYPE, signal_line_event.MATCH_TYPE, *_SEASON12_FIXED_EVENTS,
})


def _require_local_ai_player(session, player_id: str) -> None:
    if (
        not session.session_id.startswith("local-ai-")
        or session.engine.state.match_type not in LOCAL_AI_MATCH_TYPES
        or player_id not in session.slots
        or player_id in session.ai_player_ids
        or (session.engine.state.match_type in {breakpoint_event.MATCH_TYPE, eight_deployments_event.MATCH_TYPE,
                                                lock_trial_event.MATCH_TYPE, brace_trial_event.MATCH_TYPE, signal_line_event.MATCH_TYPE, *_SEASON12_FIXED_EVENTS}
            and session.engine.state.account_player_ids != (player_id,))
    ):
        raise HTTPException(status_code=403, detail="Bu yerel oturuma erişemezsiniz.")


@app.delete("/local-ai/sessions/{session_id}")
async def abandon_local_ai_session(
    session_id: str,
    player_id: str = Query(min_length=1),
) -> dict:
    try:
        session = pvp_service.get_session(session_id)
    except PvPSessionError:
        return {"session_id": session_id, "closed": True}
    _require_local_ai_player(session, player_id)
    if (session.engine.state.match_type in {pve_expedition.MATCH_TYPE, breakpoint_event.MATCH_TYPE, eight_deployments_event.MATCH_TYPE,
                                            lock_trial_event.MATCH_TYPE, brace_trial_event.MATCH_TYPE, signal_line_event.MATCH_TYPE, *_SEASON12_FIXED_EVENTS}
            and session.engine.state.status == BattleStatus.FINISHED):
        return {"session_id": session_id, "closed": True}  # Keep pending terminal delivery recoverable.
    await pvp_tick_runner.discard_session(session_id)
    return {"session_id": session_id, "closed": True}


@app.post(
    "/local-ai/sessions/{session_id}/commands"
)
async def command_local_ai_session(
    session_id: str,
    request: LocalAiBattleCommandRequest,
) -> dict:
    try:
        session = pvp_service.get_session(session_id)
        _require_local_ai_player(session, request.player_id)
        pvp_service.submit_local_command(
            session_id,
            request.player_id,
            BattleCommand(
                player_id=request.player_id,
                kind=request.kind,
                payload=request.payload,
            ),
            request.request_id,
        )
    except PvPSessionError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc
    return {
        "session_id": session_id,
        "accepted": True,
        "authority": "server_battle_engine",
    }


@app.get(
    "/local-ai/sessions/{session_id}/snapshot"
)
async def local_ai_session_snapshot(
    session_id: str,
    player_id: str = Query(min_length=1),
    cursor: int = Query(default=0, ge=0),
) -> dict:
    try:
        session = pvp_service.get_session(session_id)
        _require_local_ai_player(session, player_id)
        return _local_ai_snapshot_envelope(
            session_id,
            player_id,
            cursor,
        )
    except PvPSessionError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@app.post("/pvp/sessions")
@persistent_operation
def create_pvp_session(
    request: CreateSessionRequest,
) -> dict:
    try:
        session = pvp_service.create_session(
            request.session_id,
            setup_required=True,
            auto_start_when_ready=request.auto_start_when_ready,
            match_type="ranked_pvp",
            season_id=season_descriptor()["id"],
            ranked_eligible=True,
        )
    except PvPSessionError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return {
        "session_id": session.session_id,
        "status": session.engine.state.status.value,
        "player_count": len(session.slots),
    }


@app.post("/pvp/sessions/{session_id}/join")
@persistent_operation
def join_pvp_session(
    session_id: str,
    request: JoinSessionRequest,
) -> dict:
    try:
        slot = pvp_service.join(
            session_id,
            request.player_id,
            display_name=player_profile_service.get_or_create(request.player_id).display_name,
        )
        attach_player_progression_to_session(
            session_id,
            request.player_id,
        )
    except PvPSessionError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return {
        "session_id": session_id,
        "player_id": slot.player_id,
        "slot_index": slot.slot_index,
        "connected": slot.connected,
    }


@app.post("/pvp/sessions/{session_id}/setup")
@persistent_operation
def setup_pvp_session(
    session_id: str,
    request: SetupSessionRequest,
) -> dict:
    try:
        pvp_service.submit_setup(
            session_id,
            request.player_id,
            PvPSetupPayload(
                battle_pool_ids=tuple(request.battle_pool_ids),
                initial_modules=tuple(
                    InitialModulePlacement(
                        instance_id=item.instance_id,
                        definition_id=item.definition_id,
                        x=item.x,
                        y=item.y,
                    )
                    for item in request.initial_modules
                ),
            ),
        )
    except PvPSessionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "session_id": session_id,
        "player_id": request.player_id,
        "setup_submitted": True,
        "ready": False,
    }

@app.post("/pvp/sessions/{session_id}/ready")
async def ready_pvp_session(
    session_id: str,
    request: ReadySessionRequest,
) -> dict:
    try:
        pvp_service.set_ready(
            session_id,
            request.player_id,
            request.ready,
        )
    except PvPSessionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    await pvp_tick_runner.ensure_started(session_id)
    return {
        "session_id": session_id,
        "player_id": request.player_id,
        "ready": request.ready,
    }


@app.post("/pvp/sessions/{session_id}/start")
async def start_pvp_session(
    session_id: str,
    request: Request,
) -> dict:
    try:
        if auth_is_required():
            pvp_service.get_session(session_id).slot_for(
                request.state.authenticated_player_id
            )
        pvp_service.start(session_id)
        session = pvp_service.get_session(
            session_id
        )
        await pvp_tick_runner.ensure_started(session_id)
    except PvPSessionError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return {
        "session_id": session_id,
        "status": session.engine.state.status.value,
        "tick": session.engine.state.tick,
    }


@app.get("/pvp/sessions/{session_id}/lobby")
def pvp_lobby(session_id: str, request: Request) -> dict:
    try:
        if auth_is_required():
            pvp_service.get_session(session_id).slot_for(
                request.state.authenticated_player_id
            )
        return pvp_service.lobby_snapshot(session_id)
    except PvPSessionError as exc:
        raise HTTPException(status_code=404,detail=str(exc)) from exc


@app.get("/pvp/sessions/{session_id}/result")
def pvp_result(
    session_id: str,
    player_id: str = Query(min_length=1),
) -> dict:
    try:
        result = pvp_service.final_result_payload(
            session_id,
            player_id,
        )
        result["progression"] = (
            player_progression_service
            .player_result(
                session_id,
                player_id,
            )
        )
        return result
    except PvPSessionError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc


@app.get("/pvp/sessions/{session_id}/snapshot")
def pvp_snapshot(
    session_id: str,
    player_id: str = Query(min_length=1),
) -> dict:
    try:
        return pvp_service.snapshot(
            session_id,
            player_id,
        )
    except PvPSessionError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@app.websocket("/ws/pvp/{session_id}")
async def pvp_websocket(
    websocket: WebSocket,
    session_id: str,
    player_id: str = Query(min_length=1),
    access_token: str | None = Query(default=None),
):
    connection_id = str(uuid4())
    connected = False

    def verify_socket_identity():
        _require_worker_ownership()
        if auth_is_required():
            identity = participant_auth_service.verify_access_token(access_token or "")
            if platform_service.token_is_revoked(identity.player_id, identity.token_id):
                raise AuthenticationError("Bu cihaz oturumu sonlandırılmış.")
            review_access_service.assert_identity_allowed(identity)
            if identity.player_id != player_id:
                raise AuthenticationError("WebSocket oyuncu kimliği belirteçle eşleşmiyor.")

    async def authorize_socket():
        await asyncio.to_thread(verify_socket_identity)
        await runtime_coordinator.touch_player(player_id)

    try:
        await pvp_websocket_adapter.connect(
            connection_id=connection_id,
            session_id=session_id,
            player_id=player_id,
            socket=websocket,
            authorize=authorize_socket,
        )
        connected = True

        # Bağlantı açılışında güvenli reconnect durumu gönderilir.
        await pvp_websocket_adapter.send_reconnect_state(connection_id)

        while True:
            await pvp_websocket_adapter.handle_one(connection_id)
            await pvp_tick_runner.ensure_started(session_id)

    except WebSocketDisconnect:
        pass
    except AuthenticationError as exc:
        await websocket.close(code=4401, reason=str(exc))
    except PvPSessionError as exc:
        await websocket.close(code=4404, reason=str(exc))
    except HTTPException:
        await websocket.close(code=1013, reason="Savaş sunucusu yeniden başlatılmayı bekliyor.")
    finally:
        if connected:
            try:
                await pvp_websocket_adapter.connection_lost(
                    connection_id
                )
            except PvPSessionError:
                pass


# Retired diagnostic/admin surfaces are explicit tombstones, not a browser
# static-file 404/405 and never a way to restore live player data.
@app.api_route("/web-test", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"], include_in_schema=False)
@app.api_route("/web-test/{retired_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"], include_in_schema=False)
@app.api_route("/laboratory/{retired_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"], include_in_schema=False)
@app.api_route("/telemetry/{retired_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"], include_in_schema=False)
def retired_diagnostic_surface(retired_path: str = ""):
    # /telemetry/events is a real route declared above this catch-all.
    raise HTTPException(status_code=410, detail="Bu eski yönetim/deneme arayüzü kaldırıldı; canlı kayıtlar bu uçtan değiştirilemez.")


@contextmanager
def _review_account_operation(player_id):
    with PERSISTENT_STATE.lock, _pending_results_barrier(), _persistent_operation((player_id,)):
        if not RUNTIME_STRICT and player_id not in player_profile_service._profiles and player_data_repository.load(player_id) is not None:
            # Production's PersistentState already hydrates the locked profile.
            # JSON development must likewise keep the demo's existing progress.
            player_data_store_service.load_player(player_id)
        yield


review_access_service = ReviewAccessService(
    load_review_config(os.environ), participant_auth_service, platform_service,
    player_profile_service,
    profile_exists=lambda player_id: player_id in player_profile_service._profiles or player_data_repository.load(player_id) is not None,
    persist=persist_player_data, operation=_review_account_operation,
)
app.include_router(review_access_router(lambda: review_access_service))


# API ve WebSocket rotalarından sonra istemciyi aynı origin altında servis et.
# Geliştirmede kaynak/no-cache; üretimde doğrulanmış dist ve içerik özetli önbellek.
app.mount(
    "/",
    (ProductionStaticFiles if RUNTIME_STRICT else NoCacheStaticFiles)(
        directory=str(
            CLIENT_DIR
        ),
        html=True,
    ),
    name="project-relay-web",
)

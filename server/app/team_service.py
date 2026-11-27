"""Persistent team social state for GRIDSHARD 2.1.

Team battles deliberately use a separate, reward-free protocol contract.  The
service owns social state and idempotency receipts; player economy transfers
remain in the profile layer used by the HTTP gateway.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from threading import RLock
from uuid import uuid4

from .arena_canon import TROPHY_SCALE_VERSION, rating_on_current_scale
from .cosmetic_releases import cosmetic_options
from .safe_chat import (
    FREE_DESCRIPTION_CLOSED_MESSAGE,
    SafeChatError,
    require_preset_message,
    require_team_description_id,
    team_description_text,
)
from .text_safety import public_name_rejection


TEAM_MEMBER_LIMIT = 30
TEAM_NAME_MAX_LENGTH = 24
# Takım kurucusunun seçebileceği başvuru şartı (en az kupa). 0: şart yok.
TEAM_MIN_TROPHY_OPTIONS = (0, 100, 300, 600, 1000, 1500, 2000, 3000)
REQUEST_POLICY = {
    # A player may open one module request per week.  The requested piece
    # count is determined by the selected module's rarity.
    "common": {"weekly_limit": 1, "amount": 4},
    "rare": {"weekly_limit": 1, "amount": 3},
    "epic": {"weekly_limit": 1, "amount": 2},
    "legendary": {"weekly_limit": 1, "amount": 1},
}


# Lider Görünümü: amblem, çerçeve ve isim rengi. Takım yalnız varsayılan
# seçeneklerle başlar; diğerleri aylık takım turnuvası ödülleriyle açılır.
TEAM_APPEARANCE_OPTIONS: dict[str, tuple[str, ...]] = {
    "emblem_id": (
        "shield", "crown", "bolt", "star", "orbit",
        "gear", "swords", "wing", "circuit", "lens",
    ),
    "frame_id": ("steel", "gold", "neon", "crimson", "violet", "royal"),
    "name_color_id": ("cyan", "gold", "red", "violet", "green", "sky"),
}
TEAM_APPEARANCE_DEFAULTS = {
    "emblem_id": "shield",
    "frame_id": "steel",
    "name_color_id": "cyan",
}
LEGACY_TEAM_APPEARANCE_OPTIONS = dict(TEAM_APPEARANCE_OPTIONS)
for _reward_field, _appearance_field in (("team_emblem_id", "emblem_id"), ("team_frame_id", "frame_id"), ("team_name_color_id", "name_color_id")):
    TEAM_APPEARANCE_OPTIONS[_appearance_field] += cosmetic_options(_reward_field)
# Turnuva ödülü zaten açık bir seçeneği gösteriyorsa sıradaki kilitli seçenek
# bu sırayla açılır; böylece her ay kazanılan ödül yeni bir görünüm getirir.
TEAM_APPEARANCE_UNLOCK_ORDER: dict[str, tuple[str, ...]] = {
    "emblem_id": ("crown", "star", "bolt", "orbit", "gear", "swords", "wing", "circuit", "lens"),
    "frame_id": ("gold", "royal", "crimson", "violet", "neon"),
    "name_color_id": ("gold", "violet", "red", "green", "sky"),
}
TEAM_PRIZE_APPEARANCE_KEYS = {
    "team_emblem_id": "emblem_id",
    "team_frame_id": "frame_id",
    "team_name_color_id": "name_color_id",
}


def team_appearance_unlocked(cosmetics: dict | None) -> dict[str, list[str]]:
    """Takımın açtığı görünüm seçenekleri (varsayılanlar her zaman açıktır)."""
    stored = dict((cosmetics or {}).get("unlocked_appearance") or {})
    unlocked = {}
    for key, options in TEAM_APPEARANCE_OPTIONS.items():
        values = {TEAM_APPEARANCE_DEFAULTS[key], *map(str, stored.get(key) or [])}
        unlocked[key] = [option for option in options if option in values]
    return unlocked


def team_appearance(cosmetics: dict | None) -> dict:
    """Seçili amblem/çerçeve/isim rengini, açılmış değerlerle sınırlı döndürür."""
    source = dict(cosmetics or {})
    unlocked = team_appearance_unlocked(source)
    appearance = {}
    for key, default in TEAM_APPEARANCE_DEFAULTS.items():
        value = str(source.get(f"selected_{key}") or default)
        appearance[key] = value if value in unlocked[key] else default
    return appearance


def team_appearance_for_seed(seed: str) -> dict:
    """Yapay zekâ takımları için kararlı, çeşitli bir görünüm üretir."""
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return {
        key: options[digest[index] % len(options)]
        for index, (key, options) in enumerate(LEGACY_TEAM_APPEARANCE_OPTIONS.items())
    }


class TeamServiceError(ValueError):
    pass


class JsonTeamRepository:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = RLock()

    @property
    def backup_path(self) -> Path:
        return self.path.with_name(self.path.name + ".bak")

    def load(self) -> dict:
        with self._lock:
            if not self.path.exists():
                return {"teams": {}, "receipts": {}, "tournaments": {}}
            try:
                raw = self.path.read_text(encoding="utf-8")
                payload = json.loads(raw) if raw.strip() else {}
            except (OSError, json.JSONDecodeError) as exc:
                raise TeamServiceError("Takım verisi okunamadı.") from exc
            if not isinstance(payload, dict):
                raise TeamServiceError("Takım veri kökü nesne olmalıdır.")
            return {
                "teams": dict(payload.get("teams") or {}),
                "receipts": dict(payload.get("receipts") or {}),
                # Aylık takım turnuvası: dönem → kayıtlar ve oynanan maç ayakları.
                "tournaments": dict(payload.get("tournaments") or {}),
            }

    def save(self, payload: dict) -> None:
        with self._lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if self.path.exists():
                    backup_tmp = self.backup_path.with_name(
                        self.backup_path.name + ".tmp"
                    )
                    shutil.copy2(self.path, backup_tmp)
                    os.replace(backup_tmp, self.backup_path)
                tmp = self.path.with_name(self.path.name + ".tmp")
                tmp.write_text(
                    json.dumps(
                        payload,
                        ensure_ascii=False,
                        indent=2,
                        sort_keys=True,
                    ) + "\n",
                    encoding="utf-8",
                )
                os.replace(tmp, self.path)
            except OSError as exc:
                raise TeamServiceError("Takım verisi yazılamadı.") from exc


class InMemoryTeamRepository:
    def __init__(self):
        self.payload = {"teams": {}, "receipts": {}, "tournaments": {}}
        self._lock = RLock()

    def load(self) -> dict:
        with self._lock:
            return json.loads(json.dumps(self.payload))

    def save(self, payload: dict) -> None:
        with self._lock:
            self.payload = json.loads(json.dumps(payload))


class TeamService:
    def __init__(self, repository, now_func=None):
        self.repository = repository
        self._now_func = now_func or (lambda: datetime.now(timezone.utc))
        self._lock = RLock()

    def _now(self) -> datetime:
        value = self._now_func()
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _timestamp(self) -> str:
        return self._now().isoformat()

    def _week_key(self) -> str:
        year, week, _ = self._now().isocalendar()
        return f"{year}-W{week:02d}"

    def module_request_available(self, team: dict, player_id: str) -> bool:
        """Oyuncu bu hafta henüz modül parçası isteği açmadıysa True."""
        week_key = self._week_key()
        return not any(
            item.get("requester_id") == player_id
            and item.get("week_key") == week_key
            for item in team.get("module_requests", [])
        )

    @staticmethod
    def _fingerprint(kind: str, actor_id: str, values: dict) -> str:
        raw = json.dumps(
            {"kind": kind, "actor_id": actor_id, **values},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @staticmethod
    def _clean_request_id(request_id: str) -> str:
        clean = str(request_id or "").strip()
        if not clean or len(clean) > 120:
            raise TeamServiceError("Geçerli bir işlem kimliği gerekli.")
        return clean

    @staticmethod
    def _clean_team_name(name: str) -> str:
        clean = " ".join(str(name or "").strip().split())
        if not clean:
            raise TeamServiceError("Takım adı boş olamaz.")
        if len(clean) > TEAM_NAME_MAX_LENGTH:
            raise TeamServiceError(
                f"Takım adı en fazla {TEAM_NAME_MAX_LENGTH} karakter olabilir."
            )
        if not re.search(r"[0-9A-Za-zÇĞİÖŞÜçğıöşü]", clean):
            raise TeamServiceError("Takım adı en az bir harf veya rakam içermelidir.")
        # Herkese görünen ad: iletişim bilgisi ve kaba söz süzülür.
        rejection = public_name_rejection(clean, label="Takım adı")
        if rejection:
            raise TeamServiceError(rejection)
        return clean

    @staticmethod
    def _clean_team_description(description: str | None, description_id: str | None) -> str:
        """Takım açıklaması hazır seçeneklerden biridir; serbest metin kabul edilmez."""
        if " ".join(str(description or "").split()):
            raise TeamServiceError(FREE_DESCRIPTION_CLOSED_MESSAGE)
        try:
            return require_team_description_id(description_id)
        except SafeChatError as exc:
            raise TeamServiceError(str(exc)) from exc

    @staticmethod
    def _clean_min_trophies(value) -> int:
        try:
            number = int(value or 0)
        except (TypeError, ValueError) as exc:
            raise TeamServiceError("Kupa şartı geçersiz.") from exc
        if number not in TEAM_MIN_TROPHY_OPTIONS:
            raise TeamServiceError("Kupa şartı geçersiz.")
        return number

    @staticmethod
    def _find_team_for_player(payload: dict, player_id: str) -> dict | None:
        for team in payload["teams"].values():
            if player_id in team.get("member_ids", []):
                return team
        return None

    def _mutate(
        self,
        *,
        request_id: str,
        fingerprint: str,
        operation,
    ) -> dict:
        receipt_id = self._clean_request_id(request_id)
        with self._lock:
            payload = self.repository.load()
            receipt = payload["receipts"].get(receipt_id)
            if receipt is not None:
                if receipt.get("fingerprint") != fingerprint:
                    raise TeamServiceError(
                        "İşlem kimliği farklı bir takım işlemi için kullanılmış."
                    )
                return {**dict(receipt["result"]), "replayed": True}
            result = operation(payload)
            stored = {**result, "replayed": False}
            payload["receipts"][receipt_id] = {
                "fingerprint": fingerprint,
                "result": stored,
                "created_at": self._timestamp(),
            }
            self.repository.save(payload)
            return stored

    def has_receipt(self, request_id: str) -> bool:
        """İşlem kimliği daha önce tamamlandıysa (istek yineleniyorsa) True."""
        receipt_id = str(request_id or "").strip()
        return bool(receipt_id) and receipt_id in self.repository.load()["receipts"]

    def team_for_player(self, player_id: str) -> dict | None:
        payload = self.repository.load()
        team = self._find_team_for_player(payload, player_id)
        return json.loads(json.dumps(team)) if team else None

    def get_team(self, team_id: str) -> dict:
        payload = self.repository.load()
        team = payload["teams"].get(str(team_id))
        if team is None:
            raise TeamServiceError("Takım bulunamadı.")
        return json.loads(json.dumps(team))

    def list_teams(self) -> list[dict]:
        payload = self.repository.load()
        teams = [json.loads(json.dumps(item)) for item in payload["teams"].values()]
        teams.sort(key=lambda item: str(item.get("name", "")).casefold())
        return teams

    def create_team(
        self,
        player_id: str,
        name: str,
        request_id: str,
        *,
        description: str | None = None,
        description_id: str | None = None,
        min_trophies: int = 0,
    ) -> dict:
        clean_name = self._clean_team_name(name)
        description_id = self._clean_team_description(description, description_id)
        clean_min_trophies = self._clean_min_trophies(min_trophies)
        # Eski istemcinin (yalnız ad gönderen) makbuzu aynı parmak iziyle kalır.
        values: dict = {"name": clean_name}
        if description_id:
            values["description_id"] = description_id
        if clean_min_trophies:
            values["min_trophies"] = clean_min_trophies
        fingerprint = self._fingerprint("create", player_id, values)

        def operation(payload: dict) -> dict:
            if self._find_team_for_player(payload, player_id):
                raise TeamServiceError("Oyuncu zaten bir takımda.")
            if any(
                str(team.get("name", "")).casefold() == clean_name.casefold()
                for team in payload["teams"].values()
            ):
                raise TeamServiceError("Bu takım adı zaten kullanılıyor.")
            team_id = "team-" + hashlib.sha1(
                f"{player_id}:{request_id}:{clean_name}".encode("utf-8")
            ).hexdigest()[:12]
            team = {
                "team_id": team_id,
                "name": clean_name,
                "owner_id": player_id,
                "member_limit": TEAM_MEMBER_LIMIT,
                "member_ids": [player_id],
                "created_at": self._timestamp(),
                "description_id": description_id,
                "description": team_description_text(description_id),
                "min_trophies": clean_min_trophies,
                "module_requests": [],
                "messages": [],
                "training_challenges": [],
                "application_ids": [],
                "cosmetics": {
                    **{f"selected_{key}": value for key, value in TEAM_APPEARANCE_DEFAULTS.items()},
                    "unlocked_appearance": {
                        key: [value] for key, value in TEAM_APPEARANCE_DEFAULTS.items()
                    },
                },
            }
            payload["teams"][team_id] = team
            return {"team_id": team_id, "team": team}

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

    def join_team(
        self,
        player_id: str,
        team_id: str,
        request_id: str,
        *,
        trophies: int | None = None,
    ) -> dict:
        """Create a leader-reviewed application instead of joining immediately.

        ``trophies`` is the applicant's current trophy count; when given, the
        team's minimum-trophy requirement is enforced.
        """
        clean_team_id = str(team_id or "").strip()
        fingerprint = self._fingerprint(
            "join", player_id, {"team_id": clean_team_id}
        )

        def operation(payload: dict) -> dict:
            current = self._find_team_for_player(payload, player_id)
            if current:
                if current.get("team_id") == clean_team_id:
                    return {"team_id": clean_team_id, "team": current}
                raise TeamServiceError("Oyuncu zaten başka bir takımda.")
            pending_team = next(
                (
                    candidate
                    for candidate in payload["teams"].values()
                    if player_id in candidate.get("application_ids", [])
                ),
                None,
            )
            if pending_team is not None:
                if pending_team.get("team_id") == clean_team_id:
                    return {"team_id": clean_team_id, "team": pending_team, "application_pending": True}
                raise TeamServiceError("Önce mevcut takım başvurunun sonuçlanmasını beklemelisin.")
            team = payload["teams"].get(clean_team_id)
            if team is None:
                raise TeamServiceError("Takım bulunamadı.")
            members = list(team.get("member_ids", []))
            if len(members) >= int(team.get("member_limit", TEAM_MEMBER_LIMIT)):
                raise TeamServiceError("Takımın üye kapasitesi dolu.")
            required = int(team.get("min_trophies", 0) or 0)
            if trophies is not None and int(trophies) < required:
                raise TeamServiceError(
                    f"Bu takıma başvurmak için en az {required} kupa gerekli."
                )
            applications = team.setdefault("application_ids", [])
            if player_id not in applications:
                applications.append(player_id)
            return {
                "team_id": clean_team_id,
                "team": team,
                "application_pending": True,
            }

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

    def withdraw_application(self, player_id: str, team_id: str, request_id: str) -> dict:
        """Let an applicant take back a pending application."""
        clean_team_id = str(team_id or "").strip()
        fingerprint = self._fingerprint(
            "team_application_withdraw", player_id, {"team_id": clean_team_id}
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(clean_team_id)
            if team is None:
                raise TeamServiceError("Takım bulunamadı.")
            applications = team.setdefault("application_ids", [])
            if player_id not in applications:
                raise TeamServiceError("Bekleyen takım başvurusu bulunamadı.")
            applications.remove(player_id)
            return {"team_id": clean_team_id, "team": team, "withdrawn": True}

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

    def review_application(
        self,
        *,
        team_id: str,
        owner_id: str,
        applicant_id: str,
        accept: bool,
        request_id: str,
    ) -> dict:
        fingerprint = self._fingerprint(
            "team_application_review",
            owner_id,
            {"team_id": team_id, "applicant_id": applicant_id, "accept": bool(accept)},
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(team_id)
            if team is None or team.get("owner_id") != owner_id:
                raise TeamServiceError("Başvuruları yalnız takım yöneticisi değerlendirebilir.")
            applications = team.setdefault("application_ids", [])
            if applicant_id not in applications:
                raise TeamServiceError("Bekleyen takım başvurusu bulunamadı.")
            applications.remove(applicant_id)
            if accept:
                if self._find_team_for_player(payload, applicant_id):
                    raise TeamServiceError("Başvuran oyuncu artık başka bir takımda.")
                members = team.setdefault("member_ids", [])
                if len(members) >= int(team.get("member_limit", TEAM_MEMBER_LIMIT)):
                    raise TeamServiceError("Takımın üye kapasitesi dolu.")
                members.append(applicant_id)
            return {
                "team_id": team_id,
                "team": team,
                "applicant_id": applicant_id,
                "accepted": bool(accept),
            }

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

    def remove_member(
        self,
        *,
        team_id: str,
        owner_id: str,
        member_id: str,
        request_id: str,
    ) -> dict:
        fingerprint = self._fingerprint(
            "team_remove_member", owner_id, {"team_id": team_id, "member_id": member_id}
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(team_id)
            if team is None or team.get("owner_id") != owner_id:
                raise TeamServiceError("Üye çıkarma yetkisi takım yöneticisine aittir.")
            if member_id == owner_id:
                raise TeamServiceError("Yönetici kendisini çıkaramaz; önce yöneticiliği devret.")
            members = team.setdefault("member_ids", [])
            if member_id not in members:
                raise TeamServiceError("Oyuncu bu takımın üyesi değil.")
            members.remove(member_id)
            return {"team_id": team_id, "team": team, "removed_member_id": member_id}

        return self._mutate(request_id=request_id, fingerprint=fingerprint, operation=operation)

    def leave_team(
        self,
        *,
        team_id: str,
        player_id: str,
        request_id: str,
    ) -> dict:
        """Remove a player from their own team without orphaning ownership."""
        fingerprint = self._fingerprint(
            "team_leave", player_id, {"team_id": team_id}
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(team_id)
            if team is None:
                raise TeamServiceError("Takım bulunamadı.")
            members = team.setdefault("member_ids", [])
            if player_id not in members:
                raise TeamServiceError("Oyuncu bu takımın üyesi değil.")
            was_owner = team.get("owner_id") == player_id
            members.remove(player_id)
            successor_id = None
            dissolved = not members
            if dissolved:
                del payload["teams"][team_id]
                team = None
            elif was_owner:
                successor_id = sorted(members)[0]
                team["owner_id"] = successor_id
            return {
                "team_id": team_id,
                "team": team,
                "left_member_id": player_id,
                "successor_id": successor_id,
                "dissolved": dissolved,
            }

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

    def transfer_ownership(
        self,
        *,
        team_id: str,
        owner_id: str,
        member_id: str,
        request_id: str,
    ) -> dict:
        fingerprint = self._fingerprint(
            "team_transfer_owner", owner_id, {"team_id": team_id, "member_id": member_id}
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(team_id)
            if team is None or team.get("owner_id") != owner_id:
                raise TeamServiceError("Yöneticilik yalnız mevcut yönetici tarafından devredilebilir.")
            if member_id not in team.get("member_ids", []) or member_id == owner_id:
                raise TeamServiceError("Yöneticilik başka bir takım üyesine devredilmelidir.")
            team["owner_id"] = member_id
            return {"team_id": team_id, "team": team, "owner_id": member_id}

        return self._mutate(request_id=request_id, fingerprint=fingerprint, operation=operation)

    def set_cosmetics(
        self,
        *,
        team_id: str,
        owner_id: str,
        selections: dict,
        request_id: str,
    ) -> dict:
        clean = {str(key): str(value).strip() for key, value in selections.items() if value is not None}
        fingerprint = self._fingerprint(
            "team_cosmetics", owner_id, {"team_id": team_id, "selections": clean}
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(team_id)
            if team is None or team.get("owner_id") != owner_id:
                raise TeamServiceError("Takım görünümünü yalnız yönetici değiştirebilir.")
            cosmetics = team.setdefault("cosmetics", {})
            unlocked = team_appearance_unlocked(cosmetics)
            for key, value in clean.items():
                if key not in TEAM_APPEARANCE_OPTIONS:
                    continue
                if value not in TEAM_APPEARANCE_OPTIONS[key]:
                    raise TeamServiceError("Bu takım görünümü seçeneği bulunamadı.")
                if value not in unlocked[key]:
                    raise TeamServiceError(
                        "Bu takım görünümü henüz açılmadı; takım turnuvalarında kazanılır."
                    )
                cosmetics[f"selected_{key}"] = value
            return {"team_id": team_id, "team": team, "cosmetics": cosmetics}

        return self._mutate(request_id=request_id, fingerprint=fingerprint, operation=operation)

    # --- Aylık takım turnuvası ---------------------------------------------
    # Turnuva durumu takım kayıtlarından ayrı tutulur: takım dağılsa ya da
    # kadrosu değişse bile o ayın eşleşmeleri ve oynanan maçları korunur.

    @staticmethod
    def _tournament_period(payload: dict, period_id: str) -> dict:
        tournaments = payload.setdefault("tournaments", {})
        period = tournaments.setdefault(str(period_id), {})
        period.setdefault("registrations", {})
        period.setdefault("legs", {})
        return period

    def tournament_state(self, period_id: str) -> dict:
        payload = self.repository.load()
        period = dict((payload.get("tournaments") or {}).get(str(period_id)) or {})
        state = json.loads(json.dumps({
            "registrations": dict(period.get("registrations") or {}),
            "legs": dict(period.get("legs") or {}),
        }))
        # Kadro kupası kayıt anında sabitlenir. Ölçek sürümü olmayan kayıt 12 Ekim
        # 2026 öncesinin kupa ölçeğindedir; eşleşme hesabı güncel ölçekle yapılır.
        for record in state["registrations"].values():
            scale = record.get("trophy_scale_version", 1)
            for member in record.get("roster") or []:
                member["rating"] = rating_on_current_scale(member.get("rating", 0) or 0, scale)
        return state

    def competition_reward_state(self) -> dict:
        """Durable closing witnesses and the append-only deferred reward plan.

        Kept in the team document so JSON and transactional PostgreSQL stores
        preserve the same state across backups, restores and process restarts.
        """
        with self._lock:
            payload = self.repository.load()
            state = (payload.get('tournaments') or {}).get('_competition_rewards_v1') or {}
            return self._checked_reward_state(state)

    def competition_season_settlements(self) -> dict[str, str]:
        with self._lock:
            tournaments = self.repository.load().get('tournaments') or {}
            state = tournaments.get('_competition_rewards_v1') or {}
            return dict(state.get('season_settlements', {}))

    def record_competition_season_settlement(self, season_id: str, settled_at: datetime) -> None:
        """Record the first successful rollover in the same transaction as its rewards."""
        with self._lock:
            payload = self.repository.load()
            state = payload['tournaments']['_competition_rewards_v1']
            settlements = state.setdefault('season_settlements', {})
            if season_id not in settlements:
                settlements[season_id] = settled_at.isoformat()
                self.repository.save(payload)

    @staticmethod
    def _checked_reward_state(state):
        from .season_entitlements import fingerprint
        result = json.loads(json.dumps(dict(closures=state.get('closures', {}), deferred=state.get('deferred', []),
                                           season_settlements=state.get('season_settlements', {}))))
        for key, item in result['closures'].items():
            content = {k:item[k] for k in ('source','period_id','standings','prizes','minimum_met')}
            if key != f"{item['source']}:{item['period_id']}" or item.get('content_hash') != fingerprint(content):
                raise TeamServiceError('Yarışma kapanış kaydı doğrulanamadı.')
        for index, item in enumerate(result['deferred'], 1):
            original = result['closures'].get(item['id'], {})
            frozen = {k:item[k] for k in ('source','original_period_id','prizes')}
            if (item.get('sequence') != index or not original.get('all_reward_positions_bots')
                    or item['prizes'] != original['prizes'] or item['source'] != original['source']
                    or item['original_period_id'] != original['period_id']
                    or item.get('content_hash') != fingerprint(frozen)):
                raise TeamServiceError('Ertelenen ödül planı doğrulanamadı.')
        return result

    def close_competition_period(self, source: str, period_id: str, standings: list[dict], prizes: list[dict], *, minimum_met=True) -> dict:
        """Freeze once; append a whole all-bot prize package to the plan tail.

        No human positions are compressed. Deferred content is frozen, not a
        second allocation of its cosmetics. Publication must later schedule
        this existing package; a read can never open an unreviewed period.
        """
        from .season_entitlements import fingerprint
        if source not in {'weekly_tournament', 'team_tournament', 'season_leaderboard'}:
            raise ValueError('Unknown competition reward source')
        key = f'{source}:{period_id}'
        with self._lock:
            payload = self.repository.load()
            state = payload.setdefault('tournaments', {}).setdefault('_competition_rewards_v1', dict(closures={}, deferred=[]))
            self._checked_reward_state(state)
            if key not in state['closures']:
                ranks = {int(row['position']): row for row in standings}
                all_bots = bool(minimum_met and prizes and all(
                    ranks.get(int(prize['position']), {}).get('is_bot') or
                    ranks.get(int(prize['position']), {}).get('is_ai') for prize in prizes))
                content = dict(source=source, period_id=period_id, standings=standings, prizes=prizes, minimum_met=bool(minimum_met))
                closure = dict(content, content_hash=fingerprint(content), all_reward_positions_bots=all_bots)
                state['closures'][key] = closure
                if all_bots:
                    frozen = dict(source=source, original_period_id=period_id, prizes=prizes)
                    state['deferred'].append(dict(
                        id=key, sequence=len(state['deferred']) + 1, status='planned',
                        placement='after_reviewed_calendar', scheduled_period_id=None,
                        content_hash=fingerprint(frozen), **frozen))
                self.repository.save(payload)
            return json.loads(json.dumps(state['closures'][key]))

    def register_tournament(
        self,
        team_id: str,
        period_id: str,
        *,
        registered_by: str,
        roster: list[dict],
    ) -> dict:
        """Takımı döneme kaydeder; kayıt açıkken tekrar çağrı kadroyu yeniler."""
        with self._lock:
            payload = self.repository.load()
            team = payload["teams"].get(str(team_id))
            if team is None:
                raise TeamServiceError("Takım bulunamadı.")
            period = self._tournament_period(payload, period_id)
            previous = period["registrations"].get(str(team_id)) or {}
            record = {
                "team_name": str(team.get("name") or "Takım"),
                "registered_at": previous.get("registered_at") or self._timestamp(),
                "updated_at": self._timestamp(),
                "registered_by": str(registered_by),
                "trophy_scale_version": TROPHY_SCALE_VERSION,
                "roster": [
                    {
                        "player_id": str(member.get("player_id")),
                        "display_name": str(member.get("display_name") or member.get("player_id")),
                        "rating": max(0, int(member.get("rating", 0) or 0)),
                    }
                    for member in roster
                    if member.get("player_id")
                ],
            }
            period["registrations"][str(team_id)] = record
            self.repository.save(payload)
            return json.loads(json.dumps(record))

    def record_tournament_leg(self, period_id: str, leg_id: str, result: dict) -> bool:
        """Bir maç ayağının sonucunu bir kez yazar; tekrar gelen sonuç yok sayılır."""
        with self._lock:
            payload = self.repository.load()
            period = self._tournament_period(payload, period_id)
            if str(leg_id) in period["legs"]:
                return False
            period["legs"][str(leg_id)] = {**dict(result), "recorded_at": self._timestamp()}
            self.repository.save(payload)
            return True

    def complete_training_challenge(self, battle_session_id: str) -> bool:
        """Close accepted training invitations when their battle reaches a terminal state."""
        clean_session_id = str(battle_session_id or "").strip()
        if not clean_session_id:
            return False
        with self._lock:
            payload = self.repository.load()
            changed = False
            for team in payload["teams"].values():
                for item in team.get("training_challenges", []):
                    if (
                        item.get("battle_session_id") == clean_session_id
                        and item.get("status") == "accepted"
                    ):
                        item["status"] = "completed"
                        item["completed_at"] = self._timestamp()
                        changed = True
            if changed:
                self.repository.save(payload)
            return changed

    def grant_reward_cosmetics(
        self,
        team_id: str,
        rewards: dict,
        grant_id: str | None = None,
    ) -> dict[str, str]:
        """Takım turnuvası ödülündeki görünüm seçeneklerini takıma açar.

        Aynı turnuva ödülünü takımın her üyesi ayrı alır; ``grant_id`` ile
        takım başına yalnız bir kez açılır. Ödüldeki seçenek zaten açıksa
        sıradaki kilitli seçenek açılır. Yeni açılanları döndürür.
        """
        with self._lock:
            payload = self.repository.load()
            team = payload["teams"].get(str(team_id))
            if team is None:
                raise TeamServiceError("Ödülün bağlı olduğu takım bulunamadı.")
            cosmetics = team.setdefault("cosmetics", {})
            granted = cosmetics.setdefault("granted_reward_ids", [])
            if grant_id and grant_id in granted:
                return {}
            unlocked = team_appearance_unlocked(cosmetics)
            stored = cosmetics.setdefault("unlocked_appearance", {})
            opened: dict[str, str] = {}
            for reward_key, key in TEAM_PRIZE_APPEARANCE_KEYS.items():
                wanted = str(rewards.get(reward_key) or "").strip()
                if not wanted:
                    continue
                candidates = (wanted,) if rewards.get("cosmetic_release_id") else (wanted, *TEAM_APPEARANCE_UNLOCK_ORDER[key])
                value = next(
                    (
                        option for option in candidates
                        if option in TEAM_APPEARANCE_OPTIONS[key]
                        and option not in unlocked[key]
                    ),
                    None,
                )
                if value is None:
                    continue
                stored.setdefault(key, [TEAM_APPEARANCE_DEFAULTS[key]]).append(value)
                unlocked[key].append(value)
                opened[key] = value
            if grant_id:
                granted.append(grant_id)
                cosmetics["granted_reward_ids"] = granted
            self.repository.save(payload)
            return opened

    def create_module_request(
        self,
        *,
        team_id: str,
        player_id: str,
        module_id: str,
        rarity: str,
        request_id: str,
    ) -> dict:
        policy = REQUEST_POLICY.get(str(rarity))
        if policy is None:
            raise TeamServiceError("Modül nadirliği desteklenmiyor.")
        fingerprint = self._fingerprint(
            "module_request",
            player_id,
            {"team_id": team_id, "module_id": module_id, "rarity": rarity},
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(team_id)
            if team is None or player_id not in team.get("member_ids", []):
                raise TeamServiceError("Modül isteği için takım üyeliği gerekli.")
            week_key = self._week_key()
            used = sum(
                1
                for item in team.get("module_requests", [])
                if item.get("requester_id") == player_id
                and item.get("week_key") == week_key
            )
            if used >= 1:
                raise TeamServiceError(
                    "Bu hafta zaten bir modül parçası isteği oluşturdun."
                )
            item = {
                "request_id": "module-request-" + uuid4().hex,
                "requester_id": player_id,
                "module_id": module_id,
                "rarity": rarity,
                "requested_amount": int(policy["amount"]),
                "donated_amount": 0,
                "donors": {},
                "week_key": week_key,
                "created_at": self._timestamp(),
                "fulfilled": False,
            }
            team.setdefault("module_requests", []).append(item)
            return {
                "team_id": team_id,
                "module_request": item,
                "weekly_limit": int(policy["weekly_limit"]),
                "weekly_used": used + 1,
            }

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

    def donate_module_shard(
        self,
        *,
        team_id: str,
        player_id: str,
        module_request_id: str,
        request_id: str,
        available_amount: int,
    ) -> dict:
        fingerprint = self._fingerprint(
            "donate",
            player_id,
            {
                "team_id": team_id,
                "module_request_id": module_request_id,
            },
        )

        def operation(payload: dict) -> dict:
            if int(available_amount) < 1:
                raise TeamServiceError("Bağışlanacak modül parçası yok.")
            team = payload["teams"].get(team_id)
            if team is None or player_id not in team.get("member_ids", []):
                raise TeamServiceError("Bağış için takım üyeliği gerekli.")
            item = next(
                (
                    candidate
                    for candidate in team.get("module_requests", [])
                    if candidate.get("request_id") == module_request_id
                ),
                None,
            )
            if item is None:
                raise TeamServiceError("Modül isteği bulunamadı.")
            if item.get("requester_id") == player_id:
                raise TeamServiceError("Kendi modül isteğine bağış yapılamaz.")
            policy = REQUEST_POLICY.get(str(item.get("rarity", "")))
            requested_amount = int(item.get("requested_amount", 0) or 0)
            if policy:
                requested_amount = min(requested_amount, int(policy["amount"]))
                item["requested_amount"] = requested_amount
            remaining = requested_amount - int(item["donated_amount"])
            if remaining <= 0:
                raise TeamServiceError("Modül isteği zaten tamamlandı.")
            item["donated_amount"] = int(item["donated_amount"]) + 1
            donors = item.setdefault("donors", {})
            donors[player_id] = int(donors.get(player_id, 0)) + 1
            item["fulfilled"] = item["donated_amount"] >= requested_amount
            return {
                "team_id": team_id,
                "module_request_id": module_request_id,
                "module_id": item["module_id"],
                "requester_id": item["requester_id"],
                "donor_id": player_id,
                "amount": 1,
                "fulfilled": bool(item["fulfilled"]),
            }

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

    def post_message(
        self,
        *,
        team_id: str,
        player_id: str,
        preset_id: str,
        request_id: str,
    ) -> dict:
        # Serbest yazı yoktur: yalnız hazır mesaj kimliği kabul edilir (safe_chat.py).
        try:
            preset = require_preset_message(preset_id)
        except SafeChatError as exc:
            raise TeamServiceError(str(exc)) from exc
        fingerprint = self._fingerprint(
            "message", player_id, {"team_id": team_id, "preset_id": preset["id"]}
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(team_id)
            if team is None or player_id not in team.get("member_ids", []):
                raise TeamServiceError("Takım sohbeti için üyelik gerekli.")
            item = {
                "message_id": "message-" + uuid4().hex,
                "author_id": player_id,
                "preset_id": preset["id"],
                "text": preset["text"],
                "created_at": self._timestamp(),
                "visibility": "visible",
                "moderation_status": "preset",
                "reports": [],
            }
            messages = team.setdefault("messages", [])
            messages.append(item)
            if len(messages) > 200:
                del messages[:-200]
            return {"team_id": team_id, "message": item}

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

    def create_training_challenge(
        self,
        *,
        team_id: str,
        player_id: str,
        opponent_id: str,
        request_id: str,
    ) -> dict:
        fingerprint = self._fingerprint(
            "training_challenge",
            player_id,
            {"team_id": team_id, "opponent_id": opponent_id},
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(team_id)
            members = team.get("member_ids", []) if team else []
            if player_id not in members or opponent_id not in members:
                raise TeamServiceError("Antrenman için iki oyuncu da takım üyesi olmalı.")
            if opponent_id == player_id:
                raise TeamServiceError("Oyuncu kendisine antrenman isteği gönderemez.")
            item = {
                "challenge_id": "training-" + uuid4().hex,
                "challenger_id": player_id,
                "opponent_id": opponent_id,
                "status": "pending",
                "created_at": self._timestamp(),
                "protocol": "team_training_v1",
                "match_type": "team_training",
                "ranked": False,
                "rewards_enabled": False,
            }
            team.setdefault("training_challenges", []).append(item)
            return {"team_id": team_id, "challenge": item}

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

    def accept_training_challenge(
        self,
        *,
        team_id: str,
        player_id: str,
        challenge_id: str,
        request_id: str,
    ) -> dict:
        fingerprint = self._fingerprint(
            "training_accept",
            player_id,
            {"team_id": team_id, "challenge_id": challenge_id},
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(team_id)
            if team is None or player_id not in team.get("member_ids", []):
                raise TeamServiceError("Antrenman kabulü için takım üyeliği gerekli.")
            item = next(
                (
                    candidate
                    for candidate in team.get("training_challenges", [])
                    if candidate.get("challenge_id") == challenge_id
                ),
                None,
            )
            if item is None:
                raise TeamServiceError("Antrenman isteği bulunamadı.")
            if item.get("opponent_id") != player_id:
                raise TeamServiceError("Bu antrenman isteği başka bir üyeye ait.")
            if item.get("status") != "pending":
                raise TeamServiceError("Antrenman isteği artık beklemede değil.")
            item["status"] = "accepted"
            item["accepted_at"] = self._timestamp()
            item["battle_session_id"] = f"team-training-{challenge_id}"
            return {"team_id": team_id, "challenge": item}

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

    def decline_training_challenge(
        self,
        *,
        team_id: str,
        player_id: str,
        challenge_id: str,
        request_id: str,
    ) -> dict:
        """Mesaj kutusundan reddedilen antrenman isteğini kapatır."""
        fingerprint = self._fingerprint(
            "training_decline",
            player_id,
            {"team_id": team_id, "challenge_id": challenge_id},
        )

        def operation(payload: dict) -> dict:
            team = payload["teams"].get(team_id)
            if team is None or player_id not in team.get("member_ids", []):
                raise TeamServiceError("Antrenman isteği için takım üyeliği gerekli.")
            item = next(
                (
                    candidate
                    for candidate in team.get("training_challenges", [])
                    if candidate.get("challenge_id") == challenge_id
                ),
                None,
            )
            if item is None:
                raise TeamServiceError("Antrenman isteği bulunamadı.")
            if item.get("opponent_id") != player_id:
                raise TeamServiceError("Bu antrenman isteği başka bir üyeye ait.")
            if item.get("status") != "pending":
                raise TeamServiceError("Antrenman isteği artık beklemede değil.")
            item["status"] = "declined"
            item["declined_at"] = self._timestamp()
            return {"team_id": team_id, "challenge": item}

        return self._mutate(
            request_id=request_id,
            fingerprint=fingerprint,
            operation=operation,
        )

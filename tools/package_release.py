from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERSION = "2.5.0"
PACKAGE_LABEL = "season-one"
ARCHIVE_ROOT = f"GRIDSHARD-{VERSION}-{PACKAGE_LABEL}"

EXCLUDED_RUNTIME_PATTERNS = (
    "server/data/.auth_signing_key",
    "server/data/player_identities.json",
    "server/data/web_test_players.json*",
    "server/data/web_test_telemetry.json*",
    "server/data/web_test_battle_pool_presets.json*",
    "server/data/*.schema.json",
    "server/data/*.schema.lock",
    "server/data/*.pre-*.bak",
    "server/data/platform_state.json*",
    "server/data/*.lock",
)
EXCLUDED_NAMES = {"RELEASE_MANIFEST.json"}
STATIC_SERVER_DATA_FILES = {
    "server/data/game_updates.json",
    "server/data/cosmetic_releases_v1.json",
    "server/data/liveops_content_sources_v1.json",
    "server/data/liveops_calendar_v1.json",
    "server/data/weekly_events_v1.json",
    "server/data/arena_bot_profiles_v1.json",
    "server/data/bot_nicknames_v1.json",
    "server/data/arena_progression_v1.json",
    "server/data/module_roster_v2.json",
    "server/data/module_talents_v7.json",
    "server/data/season_module_releases_v2.json",
    "server/data/first_season_launch_v1.json",
    "server/data/release_announcements_v1.json",
    "server/data/season_transition_notices_v1.json",
    "server/data/reward_definitions_v1.json",
    "server/data/free_economy_rewards_v1.json",
    "server/data/shop_offers_v1.json",
}
GENERATED_ROOT_PATTERNS = (
    "GRIDSHARD-*.zip",
    "GRIDSHARD-*.zip.sha256",
)

PRIVATE_OR_GENERATED_PREFIXES = (
    "qa_reports/", "test-results/", "playwright-report/", "artifacts/",
    ".mobile-debug/", ".venv/", "node_modules/", "dist/", "build/", "secrets/", "deliverables/",
)
PRIVATE_FILE_PATTERNS = (
    "*.key", "*.pem", "*.p8", "*.p12", "*.pfx", "*.keystore", "*.jks",
    "*firebase-adminsdk*.json", "google-services.json", "GoogleService-Info.plist", ".env*",
    ".auth_signing_key", "auth_signing_key", "database_url", "postgres_password",
    "google_oauth_client_secret", "apple_oauth_client_secret", "play_games_client_secret", "client_secret*.json",
    "google_play_service_account.json", "google_play_wif_config", "google_play_wif_config.json",
)


def is_release_input(normalized: str) -> bool:
    # A package built on Linux must not admit Windows-style casing variants of
    # private files/directories. These names are never source inputs.
    normalized = normalized.replace("\\", "/").casefold()
    basename = normalized.rsplit("/", 1)[-1]
    if normalized.startswith(PRIVATE_OR_GENERATED_PREFIXES):
        return False
    if any(fnmatch.fnmatchcase(basename, pattern.casefold()) for pattern in PRIVATE_FILE_PATTERNS):
        return False
    if normalized in {name.casefold() for name in EXCLUDED_NAMES} or is_generated_root_artifact(normalized):
        return False
    if normalized.startswith("server/data/") and normalized not in STATIC_SERVER_DATA_FILES:
        return False
    return not any(fnmatch.fnmatch(normalized, pattern) for pattern in EXCLUDED_RUNTIME_PATTERNS)


def is_generated_root_artifact(normalized: str) -> bool:
    return "/" not in normalized and any(
        fnmatch.fnmatchcase(normalized.casefold(), pattern.casefold())
        for pattern in GENERATED_ROOT_PATTERNS
    )


def release_files() -> list[Path]:
    output = subprocess.check_output(
        [
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
        ],
        cwd=ROOT,
        env=os.environ.copy(),
    )
    paths: list[Path] = []
    for raw in output.decode("utf-8").split("\0"):
        if not raw:
            continue
        normalized = raw.replace("\\", "/")
        # Runtime state and secrets are never release inputs, even when a new
        # filename is accidentally tracked or the ignore rules drift.
        if not is_release_input(normalized):
            continue
        path = ROOT / normalized
        # Do not follow a tracked link/junction to files outside this checkout,
        # or to a private runtime path disguised by a harmless archive name.
        resolved = path.resolve()
        if path.is_symlink() or not resolved.is_relative_to(ROOT.resolve()):
            raise ValueError(f"Release input is not a regular checkout path: {normalized}")
        if not is_release_input(resolved.relative_to(ROOT.resolve()).as_posix()):
            raise ValueError(f"Release input resolves to a private path: {normalized}")
        if path.is_file():
            paths.append(path)
    return sorted(paths, key=lambda item: item.relative_to(ROOT).as_posix())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assert_canonical_migration_bytes(files: list[Path]) -> None:
    """SQL checksums are persisted in PostgreSQL; checkout newline conversion is unsafe."""
    for path in files:
        relative = path.relative_to(ROOT).as_posix()
        if not relative.startswith("server/migrations/") or not relative.endswith(".sql"):
            continue
        canonical = subprocess.check_output(["git", "show", ":" + relative], cwd=ROOT)
        if path.read_bytes() != canonical:
            raise ValueError("Migration bytes differ from the Git index (including line endings): " + relative)


def published_s1_files() -> dict[str, bytes]:
    sys.path.insert(0, str(ROOT))
    from tools.prepare_s2_reward_draft import FROZEN, published_s1_catalog

    _, registry = published_s1_catalog()
    return {
        "server/data/first_season_launch_v1.json": (FROZEN / "first_season_launch_v1.json").read_bytes(),
        "server/data/cosmetic_releases_v1.json": (json.dumps(registry.document, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    }


def main(output_dir: Path | None = None, *, include_published_s1: bool = False) -> int:
    release_dir = (output_dir or ROOT).resolve()
    release_dir.mkdir(parents=True, exist_ok=True)
    archive = release_dir / f"GRIDSHARD-{VERSION}-{PACKAGE_LABEL}.zip"
    checksum = release_dir / f"GRIDSHARD-{VERSION}-{PACKAGE_LABEL}.zip.sha256"
    files = release_files()
    assert_canonical_migration_bytes(files)
    overrides = published_s1_files() if include_published_s1 else {}
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        text=True,
    ).strip()
    manifest = {
        "project": "GRIDSHARD",
        "version": VERSION,
        "package_label": PACKAGE_LABEL,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_commit": commit,
        "working_tree_changes_included": bool(subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT).strip()),
        "runtime_player_and_telemetry_data_included": False,
        "file_count": len(files),
        "files": [path.relative_to(ROOT).as_posix() for path in files],
        "published_s1_overrides": {name: hashlib.sha256(body).hexdigest() for name, body in overrides.items()},
    }

    with zipfile.ZipFile(
        archive,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as package:
        for path in files:
            relative = path.relative_to(ROOT).as_posix()
            if relative in overrides:
                package.writestr(f"{ARCHIVE_ROOT}/{relative}", overrides[relative])
            else:
                package.write(path, f"{ARCHIVE_ROOT}/{relative}")
        package.writestr(
            f"{ARCHIVE_ROOT}/RELEASE_MANIFEST.json",
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        )

    digest = sha256(archive)
    checksum.write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    print(f"Paket: {archive}")
    print(f"SHA-256: {digest}")
    print(f"Dosya: {len(files)} + RELEASE_MANIFEST.json")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="GRIDSHARD tam kaynak paketini üretir.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT,
        help="ZIP ve SHA-256 dosyalarının yazılacağı klasör.",
    )
    parser.add_argument("--published-s1", action="store_true", help="Preserve the pinned live S1 catalog in a production candidate")
    args = parser.parse_args()
    raise SystemExit(main(args.output_dir, include_published_s1=args.published_s1))

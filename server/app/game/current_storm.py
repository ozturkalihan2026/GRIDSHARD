"""Battle-clock schedule for the Current Storm prototype."""

MATCH_TYPE = "current_storm"
FIRST_START_MS = 30_000
CYCLE_MS = 40_000
WARNING_MS = 5_000
DURATION_MS = 10_000
PULSE_MS = 5_000
WAVE_COUNT = 2
END_MS = FIRST_START_MS + (WAVE_COUNT - 1) * CYCLE_MS + DURATION_MS


def bonus_due(elapsed_ms: int) -> bool:
    if not FIRST_START_MS <= elapsed_ms < END_MS:
        return False
    offset = (elapsed_ms - FIRST_START_MS) % CYCLE_MS
    return offset < DURATION_MS and offset % PULSE_MS == 0


def phase_at(elapsed_ms: int) -> dict:
    if elapsed_ms >= END_MS:
        return {"phase": "ended", "remaining_ms": 0}
    if elapsed_ms < FIRST_START_MS:
        remaining = FIRST_START_MS - elapsed_ms
    else:
        offset = (elapsed_ms - FIRST_START_MS) % CYCLE_MS
        if offset < DURATION_MS:
            return {"phase": "active", "remaining_ms": DURATION_MS - offset}
        remaining = CYCLE_MS - offset
    return {"phase": "warning" if remaining <= WARNING_MS else "calm", "remaining_ms": remaining}

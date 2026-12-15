"""Tests for the "is a render needed?" check. Run with:  python -m pytest -q"""

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "render"))

from check_frames import TZ, needs_render  # noqa: E402


def frames(day: str, hours=range(24)):
    return [f"{day}-{h:02d}.png" for h in hours]


def at(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=TZ)


def test_today_missing_renders():
    needed, reason = needs_render(frames("20261214"), at("2026-12-15T09:00"))
    assert needed and "today" in reason


def test_empty_manifest_renders():
    assert needs_render([], at("2026-12-15T09:00"))[0]


def test_morning_with_today_skips():
    # tomorrow's prices are not published yet, so there is nothing new to render
    assert not needs_render(frames("20261215"), at("2026-12-15T09:00"))[0]


def test_afternoon_without_tomorrow_renders():
    needed, reason = needs_render(frames("20261215"), at("2026-12-15T16:30"))
    assert needed and "tomorrow" in reason


def test_before_main_run_without_tomorrow_skips():
    # prices may already be out at 14:00, but tomorrow's frames are expected from 16:30
    assert not needs_render(frames("20261215"), at("2026-12-15T16:29"))[0]


def test_afternoon_with_tomorrow_skips():
    names = frames("20261215") + frames("20261216")
    assert not needs_render(names, at("2026-12-15T17:30"))[0]


def test_late_delayed_run_after_midnight_skips():
    # a GitHub run delayed past midnight finds today's frames from yesterday's render
    names = frames("20261215") + frames("20261216")
    assert not needs_render(names, at("2026-12-16T03:52"))[0]


def test_next_morning_check_after_failed_evening_renders():
    # all evening runs failed: at 06:30 the site still only has yesterday's frames
    needed, reason = needs_render(frames("20261214"), at("2026-12-15T06:30"))
    assert needed and "today" in reason


def test_next_morning_check_after_good_evening_skips():
    names = frames("20261214") + frames("20261215")
    assert not needs_render(names, at("2026-12-15T06:30"))[0]


def test_ignores_non_frame_lines():
    assert needs_render(["", "notes.txt"], at("2026-12-15T09:00"))[0]

#!/usr/bin/env python3
"""Check whether the published frames are up to date, so a render can be skipped.

The published frames/manifest.txt is the state: no extra bookkeeping is needed.
A render is needed when
  - today's frames are missing, or
  - it is TOMORROW_FROM (16:30 Finnish time, the main run) or later and tomorrow's
    frames are missing. Before that, missing tomorrow's frames are expected.

Exit code 0: up to date, nothing to do.  Exit code 1: a render is needed
(also when the manifest cannot be downloaded, since an extra render is harmless).
In GitHub Actions the result is also written to $GITHUB_OUTPUT as needed=true/false.

Standard library only, so it runs without installing anything.

Usage:
    python check_frames.py --url https://<user>.github.io/kindle-spot-price/
"""

from __future__ import annotations

import argparse
import os
import sys
import time
import urllib.request
from datetime import datetime, time as dtime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo(os.environ.get("KSP_TIMEZONE", "Europe/Helsinki"))
# Tomorrow's frames are expected from the main run on: prices are published around
# 14:00 Finnish time, the external timer starts the main render at 16:30.
TOMORROW_FROM = dtime(16, 30)


def needs_render(names: list[str], now: datetime) -> tuple[bool, str]:
    """Decide from the manifest's file names (YYYYMMDD-HH.png) whether to render."""
    local = now.astimezone(TZ)
    today = f"{local:%Y%m%d}"
    tomorrow = f"{local + timedelta(days=1):%Y%m%d}"
    days = {n.split("-", 1)[0] for n in names if n.endswith(".png")}
    if today not in days:
        return True, f"today's frames ({today}) are missing"
    if local.time() >= TOMORROW_FROM and tomorrow not in days:
        return True, f"tomorrow's frames ({tomorrow}) are missing"
    if tomorrow in days:
        return False, f"up to date: frames for {today} and {tomorrow} are published"
    return False, f"up to date: frames for {today} are published, tomorrow's are expected from {TOMORROW_FROM:%H:%M}"


def fetch_manifest(base_url: str) -> list[str]:
    url = base_url.rstrip("/") + f"/frames/manifest.txt?t={int(time.time())}"   # avoid a cached copy
    req = urllib.request.Request(url, headers={"User-Agent": "kindle-spot-price-check"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return [line.strip() for line in r.read().decode().splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True, help="base URL of the published site")
    ap.add_argument("--now", help="pretend the current local time is this (ISO format)")
    args = ap.parse_args(argv)

    now = datetime.now(TZ)
    if args.now:
        now = datetime.fromisoformat(args.now)
        if now.tzinfo is None:
            now = now.replace(tzinfo=TZ)

    try:
        needed, reason = needs_render(fetch_manifest(args.url), now)
    except Exception as e:  # noqa: BLE001 - any failure means: render to be safe
        needed, reason = True, f"could not read the manifest ({e})"

    print(("render needed: " if needed else "") + reason)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"needed={'true' if needed else 'false'}\n")
    return 1 if needed else 0


if __name__ == "__main__":
    sys.exit(main())

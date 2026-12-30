# Update strategy

How a new image gets from the price API onto a Kindle that is locked most of the day.
Everything here was measured on a Kindle Paperwhite 3, firmware 5.16.2.1.1.

## The idea in one paragraph

Day-ahead prices are fixed the afternoon before, so every hourly image can be rendered in
advance. The cloud renders a day's images once, the Kindle downloads them once (in the evening,
on Wi-Fi), and from then on it only needs to **copy the right file at the right hour**, which
needs no network. While the Kindle is locked, a hardware alarm wakes it briefly at each full
hour to do that copy and redraw the screen.

## 1. Cloud: render ahead

An external timer starts the GitHub Actions workflow through the `workflow_dispatch` API.
The workflow has no `schedule:` trigger (see below).

| When (Finnish time) | `force` | What |
|---|---|---|
| ~14:00 | | Nord Pool publishes tomorrow's prices |
| **16:30** | `true` | main run: always renders `frames/YYYYMMDD-HH.png` for today and tomorrow (up to 48 images, ~30 KB each) plus `frames/manifest.txt` and publishes them on GitHub Pages |
| 17:30, 19:00, 21:00 | `false` | same-day rescue: render only if tomorrow's frames are still missing |
| 06:30 next day | `false` | next-day rescue: render only if today's frames are missing (every evening run failed). Before the Kindle's first wake-up at 07:00; the Kindle downloads them the next time it is unlocked on Wi-Fi |
| any push to `main`, **Run workflow** button | `true` | always render (design or code changes) |

**The published manifest is the state.** With `force=false` the workflow's first job reads
`frames/manifest.txt` from the live site (`render/check_frames.py`) and renders only if
- today's frames are missing, or
- it is 16:30 or later and tomorrow's frames are missing.

Otherwise it ends after the ~10 s check job; nothing is rendered or deployed again. No state
file is needed, and a failed render is retried by the next check.

**Why the 16:30 run does not check:** the check's own boundary is 16:30. A timer firing a few
seconds early (16:29:5x) would be told "tomorrow's frames are not expected yet" and the day's
main run would be lost. The checks run at 17:30 or later, far from the boundary.

**Why no GitHub schedule:** GitHub's scheduler is not punctual. Measured Nov 21 – Dec 15
2026: with 4 and later 8 cron slots a day, only one scheduled run a day started (none on 3
days), drifting from ~2 h to 15 h late, past midnight. A run after midnight can only render
the new day (its next day's prices are not out yet), so the Kindle's evening download found
nothing and the morning had no image. GitHub also disables scheduled workflows after 60 days
without repository activity. Runs started by `workflow_dispatch` or a push start within
seconds.

### The external timer

In use: systemd timers on a Linux VM (Ubuntu 24.04), set up with
[`deploy/vm/`](../deploy/vm/README.md). Any other host works too; it only has to send this
request at the times above:

```sh
curl -fsS -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/<user>/kindle-spot-price/actions/workflows/update.yml/dispatches \
  -d '{"ref":"main","inputs":{"force":"false"}}'     # "true" for the 16:30 main run
```

- Token: a fine-grained personal access token for this repository only, permission
  **Actions: Read and write**. Keep it out of the repository.
- Times are Finnish local time; let the timer handle DST (e.g. `CRON_TZ=Europe/Helsinki`).
- Log every call with its time and HTTP result (GitHub answers 204 on success). The
  render/skip decision itself is visible in the workflow run's `check` job.

Each frame is complete for its hour: the "now" marker, the current price and the laundry
window for the rest of that day are already drawn in.

## 2. Kindle awake: download and switch

`ss_on.sh` starts a small updater (`/var/local/sslive/sslive_daemon.sh`) with two loops.
Both are frozen while the Kindle sleeps and cost nothing then.

- **Download** only when needed: the current hour's image is missing, or it is after 18:00 and
  tomorrow's images are not there yet. Needs Wi-Fi; at most one attempt every 30 minutes; waits
  up to 30 s for Wi-Fi to reconnect after a wake-up. Downloads only missing files, checks each
  one (PNG signature and 1072 × 1448 size), deletes the previous day's.
- The hourly switch happens before any download attempt, so a missing Wi-Fi connection never
  delays it.
- **Switch** at every full hour and right after unlocking: copy the current hour's frame into
  the 20 lock-screen slots (`bg_ss00.png` … `bg_ss19.png`) of the bind-mounted folder.
- Tapping **Lockscreen ON / Refresh** re-downloads everything (useful after a design change).
- Images for past days are never downloaded, even if an outdated manifest still lists them.

## 3. Kindle locked: timed wake-up

### What the power daemon does

Events from `com.lab126.powerd` (logged with `kindle/tools/wake_diag.sh`):

```
press power button     goingToScreenSaver
~60 s later            readyToSuspend 10, 8, 7, ... 1      (several, a few seconds apart)
                       suspending "mem"                     deep sleep
alarm or button        wakeupFromSuspend <seconds slept>
                       resuming
unlock                 outOfScreenSaver, exitingScreenSaver
```

### What we do

| Event | Action |
|---|---|
| `readyToSuspend` | write the alarm: next full hour + 30 s, or `QUIET_END:00:30` if the next hour is in the quiet hours. Re-written on every `readyToSuspend`; a suspend clears it. |
| `wakeupFromSuspend` | if the time matches our alarm (±2 min): copy the hour's frame into the slots and redraw with `eips -f -g` (~1 s). Otherwise the user woke it up: nothing special. The hourly timer loop wakes up at the same moment and may hold the lock for ~30 s (after 18:00 it waits for Wi-Fi, which is off); the redraw waits for it (max 40 s) rather than being skipped. |
| `outOfScreenSaver` | normal update (download if needed, switch) |

The device then goes back to sleep on its own; no extra code is needed for that.

### How the alarm is set

- powerd's `rtcWakeup` property is accepted but **did not wake the device** (test 1).
- Writing the alarm directly works: `echo 0 > /sys/class/rtc/rtc1/wakealarm`, then
  `echo <epoch seconds> > /sys/class/rtc/rtc1/wakealarm`. Target 19:35:45, woke up 19:35:46
  (test 2). The same approach is used by the kindle-dash project.
- Hour boundaries are computed in UTC epoch seconds; Finnish time is a whole number of hours
  from UTC, so a UTC hour boundary is also a local one. The Kindle labels its clock `EEST` in
  November, but its wall-clock time is right, so frames are picked with the local `date`.

### Settings: `/mnt/us/sslive/config.txt`

```
WAKE=1          # 0 turns timed wake-ups off
QUIET_START=23  # no wake-ups from 23:00 ...
QUIET_END=7     # ... to 07:00; first wake-up at 07:00
```

Read at every lock, no restart needed. **Lockscreen OFF** clears the alarm.

## Known limitation: awake time per wake-up

The redraw takes about 1 second and the screen stays on the lock screen. But powerd keeps the
device awake for about **95 seconds** after a timed wake-up before it suspends again (the same
~60 s wait as after pressing the power button, plus its countdown). Measured: woke 19:35:46,
suspended 19:37:21.

With 16 wake-ups a day that is roughly 25 minutes of idle awake time, estimated at around 1 %
of the battery per day. Accepted for now. The log records the battery level at every timed
wake-up (`timed wake: showing … battery N%`), so the real cost can be measured. A possible
later optimisation is to ask for an earlier suspend.

## Tools

| Script | Purpose |
|---|---|
| `kindle/tools/ss_diag.sh` | lock-screen files, tools, screen size (read-only) |
| `kindle/tools/wake_diag.sh` | powerd properties, RTC devices, 4 minutes of power events (read-only) |
| `kindle/tools/wake_test.sh` | one-shot wake-up test: arms rtc1, redraws once, logs timing and battery |

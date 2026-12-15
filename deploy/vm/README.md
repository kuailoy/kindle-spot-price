# External timer on a Linux VM (systemd)

Starts the GitHub workflow every day; see [docs/update-strategy.md](../../docs/update-strategy.md)
for why. Target: Ubuntu 24.04 (any Linux with systemd ≥ 247 and curl works).

| Timer | When (Finnish time) | Calls |
|---|---|---|
| `ksp-main.timer` | 16:30 | `ksp-dispatch@true` – main run, always renders |
| `ksp-check.timer` | 17:30, 19:00, 21:00, 06:30 | `ksp-dispatch@false` – workflow renders only if images are missing |

systemd timers instead of crontab: the times are written in `Europe/Helsinki` whatever the VM's
own time zone is (DST included), a run missed while the VM was off is made up after boot
(`Persistent=true`), and output goes to the journal.

## 1. Token (on github.com)

**Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**

- Repository access: **Only select repositories → kindle-spot-price**
- Permissions → Repository permissions → **Actions: Read and write** (nothing else)
- Expiration: your choice. When it expires the log shows `HTTP 401`; create a new one and
  replace the file (step 4).

## 2. Install (on the VM)

```sh
git clone https://github.com/kuailoy/kindle-spot-price.git
cd kindle-spot-price/deploy/vm
sudo ./install.sh                 # asks for the token (input hidden)
```

Installs `/usr/local/bin/ksp-dispatch`, the three units in `/etc/systemd/system/`, and
`/etc/kindle-spot-price/{env,token}` (token: root only, 600). The service runs as a throwaway
user (`DynamicUser`) and gets the token through systemd credentials, never on a command line.

## 3. Check

```sh
systemctl list-timers 'ksp-*'                    # next run times
sudo systemctl start ksp-dispatch@false.service  # test now: check only, safe any time
journalctl -u 'ksp-dispatch@*' -n 20 --no-pager  # log
```

A good run logs `force=false: workflow started (HTTP 204, attempt 1)`; then the run appears in
GitHub's Actions tab, and its `check` job says whether it rendered or skipped.
Failures: `FAILED, HTTP 401/403/404 …` with a hint; `systemctl --failed` lists them too.

To see the timer times in Helsinki time: `systemd-analyze calendar '*-*-* 16:30:00 Europe/Helsinki'`.

## 4. Maintenance

- New token: `sudo sh -c 'umask 077; cat > /etc/kindle-spot-price/token'`, paste, Ctrl-D.
- After `git pull`: run `sudo ./install.sh` again (keeps token and env).
- Remove:
  ```sh
  sudo systemctl disable --now ksp-main.timer ksp-check.timer
  sudo rm /etc/systemd/system/ksp-{main,check}.timer /etc/systemd/system/ksp-dispatch@.service \
          /usr/local/bin/ksp-dispatch
  sudo rm -r /etc/kindle-spot-price
  sudo systemctl daemon-reload
  ```

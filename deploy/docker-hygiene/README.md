# Docker/journald disk hygiene (PLAN-fix-limitations-and-24x7.md P2.5)

This host's disk was at 91% used (20G free of 216G) when this was added,
with 13.58GB of Docker build cache -- these caps and the weekly prune
keep it from filling up unattended. Needs root; none of it applies
itself, and nothing here runs automatically until installed.

## 1. Cap container log size

Merge `daemon-log-caps.json`'s two keys into `/etc/docker/daemon.json`
(don't overwrite it -- this host's daemon.json already has `bip` and
`default-address-pools` that must stay). Then restart Docker -- this
only changes the default for *newly created* containers, so nothing
retroactively truncates an existing container's logs, and a plain
`systemctl restart docker` does not stop already-running containers
(containerd keeps them alive independently; only the dockerd supervisor
itself restarts).

```
sudo systemctl restart docker
```

## 2. Cap journald size

```
sudo mkdir -p /etc/systemd/journald.conf.d
sudo cp journald-size-cap.conf /etc/systemd/journald.conf.d/
sudo systemctl restart systemd-journald
```

## 3. Weekly prune of dangling images + old build cache

**Never `docker image prune -a`** anywhere on this host -- see the
comment in `ctf-docker-prune.sh`. This only removes images with no tag
at all and build cache older than a week; a box's own tagged image is
never a dangling image, so this never touches it.

```
sudo cp ctf-docker-prune.sh /usr/local/sbin/
sudo chmod +x /usr/local/sbin/ctf-docker-prune.sh
sudo cp ctf-docker-prune.service ctf-docker-prune.timer /etc/systemd/system/
# Edit ctf-docker-prune.service's <USER> first (or drop User=/Group= to run as root).
sudo systemctl daemon-reload
sudo systemctl enable --now ctf-docker-prune.timer
```

Check it's scheduled: `systemctl list-timers ctf-docker-prune.timer`.
Run it once by hand to confirm it works before waiting a week:
`sudo systemctl start ctf-docker-prune.service && systemctl status ctf-docker-prune.service`.

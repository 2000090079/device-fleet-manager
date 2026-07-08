# Device Fleet Configuration Manager

A fleet configuration and orchestration platform for IoT/edge Linux
devices, built the way utility and IoT companies manage large device
fleets in production: a Python control-plane API that drives Ansible
against the fleet over SSH, with a live dashboard on top.

A FastAPI backend triggers Ansible playbooks (via `ansible-runner`)
against a small fleet of simulated edge devices, collects telemetry and
deployment results back into MongoDB, and exposes both a REST API and a
React dashboard for operating the fleet.

## Features

- **Fleet health checks & telemetry** — pings every device over SSH and
  collects CPU load, memory, and disk usage into MongoDB.
- **Zero-downtime rolling updates** — deploys a new web service version
  one host at a time, using an atomic release-symlink swap and a graceful
  `nginx` reload (no dropped connections), with automatic rollback if a
  host fails its post-deploy health check.
- **REST API** for triggering deployments, checking device/deployment
  status, and tailing deployment logs.
- **Live dashboard** — fleet status grid (online / offline / updating),
  one-click deploy triggers, and a real-time-ish log viewer for the
  active deployment.

## Architecture

```
 React dashboard  ── fetch ──▶  FastAPI (api/)
                                     │
                                     │  ansible-runner
                                     ▼
                             ansible-playbook  ── SSH ──▶  target1 / target2 / target3
                                     │                       (simulated edge devices)
                                     ▼
                                 MongoDB  ◀── device status & telemetry
```

| Path | What it is |
|---|---|
| [`api/`](api) | FastAPI app. Wraps `ansible-runner` to launch playbooks in a background thread, parses the resulting event stream, and syncs device status/telemetry into MongoDB. |
| [`ansible/`](ansible) | The actual automation: inventory, `ansible.cfg`, playbooks, roles, and the SSH key used to reach the fleet. Mounted read-only into the API container so playbooks can be edited/versioned independently of the app. |
| [`docker/target-host/`](docker/target-host) | The simulated edge device: bare Ubuntu + `sshd`, key-only auth, no password login. Three instances (`target1`, `target2`, `target3`) stand in for a small device fleet. |
| [`frontend/`](frontend) | React (Vite) fleet dashboard. Talks to the API directly from the browser, not through the Docker network. |

## Tech stack

Python (FastAPI, `ansible-runner`, Motor/MongoDB) · Ansible (playbooks +
roles, SSH transport) · Docker Compose · MongoDB · React (Vite)

## Getting started

Requires Docker + Docker Compose. ([Colima](https://github.com/abiosoft/colima)
works fine as the runtime if you don't want Docker Desktop:
`brew install colima docker docker-compose && colima start`.)

```bash
# 1. Generate the SSH keypair Ansible uses to reach the fleet (dev-only:
#    one shared key baked into every target image via authorized_keys)
./scripts/generate-ssh-keys.sh

# 2. Build and start everything
docker compose up --build

# 3. Trigger a fleet health-check / metrics sweep
curl -X POST http://localhost:8000/deployments \
  -H 'Content-Type: application/json' \
  -d '{"playbook_key": "ping-metrics"}'
# -> {"deployment_id": "...", "status": "running"}

# 4. First-time install of the web service across the whole fleet
curl -X POST http://localhost:8000/deployments \
  -H 'Content-Type: application/json' \
  -d '{"playbook_key": "deploy-webservice", "extravars": {"app_version": "1.0.0"}}'

# 5. Roll out a new version, one host at a time, with auto-rollback on failure
curl -X POST http://localhost:8000/deployments \
  -H 'Content-Type: application/json' \
  -d '{"playbook_key": "rolling-update", "extravars": {"app_version": "1.1.0"}}'

# 6. Check device status
curl http://localhost:8000/devices | jq

# 7. Dashboard
open http://localhost:5173
```

## API reference

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/devices` | List fleet inventory + last known status/metrics |
| `GET` | `/devices/{device_id}` | Single device detail |
| `POST` | `/deployments` | Trigger a playbook run (202, async). Body: `{"playbook_key": "ping-metrics" \| "deploy-webservice" \| "rolling-update", "limit": "target1", "extravars": {"app_version": "1.1.0"}}` (`limit`/`extravars` optional) |
| `GET` | `/deployments/{id}` | Deployment status + stats (ok/changed/failures/...) |
| `GET` | `/deployments/{id}/logs` | Raw stdout lines collected so far |
| `GET` | `/health` | Liveness probe |

While `deploy-webservice`/`rolling-update` run, affected devices show
`status: "updating"` in `/devices`; they flip to `online`/`offline`
afterward based on the run's actual per-host result.

## How zero-downtime rolling updates work

[`deploy_webservice.yml`](ansible/playbooks/deploy_webservice.yml) does the
first-ever install across the whole fleet in parallel — fine, since nothing
is serving traffic yet. Every update after that goes through
[`rolling_update.yml`](ansible/playbooks/rolling_update.yml) instead, which
updates one host at a time (`serial: 1`):

1. Render the new version into `/opt/fleet-app/releases/<version>/`
   (the old release directory is untouched, still being served).
2. Atomically swap the `/opt/fleet-app/current` symlink to point at it.
3. `nginx -s reload` — a graceful reload of nginx's worker processes, not
   a restart, so in-flight requests finish on the old workers while new
   requests go to the new release. No dropped connections.
4. Health-check `http://<host>/` and confirm it's serving the new version.
5. If the health check fails, [`rollback.yml`](ansible/roles/webservice/tasks/rollback.yml)
   swaps the symlink back to the previous release, reloads nginx again, and
   re-verifies — then the host is marked failed (not silently "fixed") so
   it shows up in the deployment stats. `max_fail_percentage: 0` means the
   rollout stops there rather than continuing to push a bad release to the
   remaining hosts.

There's no init system in the target containers (`sshd` is PID 1, not
systemd), so nginx is started/reloaded directly (`nginx` / `nginx -s
reload`) rather than through `systemctl` — see the comments in
[`docker/target-host/Dockerfile`](docker/target-host/Dockerfile) and
[`roles/webservice/tasks/deploy.yml`](ansible/roles/webservice/tasks/deploy.yml).

Verified end to end against real containers: `deploy-webservice` installs
nginx and starts serving 1.0.0 on all three hosts; `rolling-update` to a
new version rolls out one host at a time with staggered deploy timestamps
proving the sequential order and zero dropped connections; a `limit`-scoped
update to a single host leaves the other two untouched; and the rollback
path was verified by replaying the same release/symlink/rollback tasks
against a throwaway directory (first deploy has no previous release,
second deploy correctly captures the prior release path, rollback restores
the previous content).

## Why SSH instead of the Docker connection plugin

Ansible can reach Docker containers directly via `ansible_connection: docker`
(no SSH needed), but that only works because the control node has the
Docker socket. Real device fleets don't offer that — they're reached over
the network, over SSH. Using real `sshd` containers here means the
inventory, `ansible.cfg`, and playbooks all look and behave like the real
thing.

## Engineering notes

A few non-obvious things worth knowing if you're reading the code:

- **Ansible's string-typing quirk.** Ansible only returns native Python
  types (int/float/bool) from a *single* top-level `"{{ expr }}"` template;
  every value nested inside the `device_metrics` dict in
  [`fleet_ping_metrics.yml`](ansible/playbooks/fleet_ping_metrics.yml)
  comes back as a **string**, even values piped through `| int` or
  `| float`. The API doesn't fight this —
  [`Device`](api/app/models/device.py)'s Pydantic fields are typed
  `int`/`float`, so constructing the model coerces `"4"` → `4` and
  `"12.0"` → `12.0` before anything hits Mongo.

- **`ansible_facts.mounts` excludes a container's own root filesystem.**
  Inside Docker, the root is an overlay2 mount that Ansible's fact
  gathering doesn't report at all (confirmed by fetching `ansible_mounts`
  directly against a target container — it only listed the bind-mounted
  `/etc/resolv.conf` etc.). Disk usage is collected with `df -kP /`
  instead, which reads the mount table directly regardless of filesystem
  type.

- **A stale, empty `/run/nginx.pid`** gets left behind by nginx's own
  package install (even though it's never actually started — that's what
  the `policy-rc.d` guard in the Dockerfile is for). A naive `cat
  /run/nginx.pid` check would think nginx is already running and try
  `nginx -s reload` on nothing. Fixed by checking the real process table
  (`pgrep -x nginx`) instead of a file's mere existence.

- **`ansible-runner` doesn't create `private_data_dir` itself** — it
  expects the directory to already exist and raises `ValueError` if not.
  See [`ansible_service.py`](api/app/services/ansible_service.py).

- **Playbook paths are relative to `ansible-runner`'s `project_dir`**
  (`/ansible`), not to wherever the playbook file lives — so playbook
  filenames in [`deployments.py`](api/app/routers/deployments.py)'s
  `ALLOWED_PLAYBOOKS` need the `playbooks/` prefix.

## Dashboard

Plain fetch calls + polling (no Redux/React Query) — devices refresh every
3s, and while a deployment is active the log viewer polls
`/deployments/{id}` + `/deployments/{id}/logs` every 1.5s until it leaves
`running`. That's "near-real-time," not a websocket; fine at this scale
(3 hosts, human-paced playbook runs), but a real fleet dashboard at higher
host counts would want SSE or a websocket instead of polling.

## Roadmap

- Auth on the API (currently wide open — fine for local demo only)
- WebSocket/SSE log streaming (currently polling, see above)
- Per-host "updating" status during a rolling update (currently the whole
  target set flips to `updating` at once, not host-by-host as the rollout
  progresses)

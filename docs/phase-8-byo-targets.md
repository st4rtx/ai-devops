# Phase 8 — BYO Targets (Docker via SSH + External Kubernetes)

> Status: ✅ Implemented
> Goal: let each tenant deploy to their own infrastructure — a Docker host
> reached over SSH, or an external Kubernetes cluster reached via uploaded
> kubeconfig — without exposing the platform's own cluster.

## Why

Until now, DeployAgent always ran the rollout as a Kubernetes Job in the
**platform's** in-cluster runtime. Real customers want to:

1. Plug a GitHub repo into the platform.
2. Plug their own server (a VM with Docker, or their own EKS/GKE/AKS cluster).
3. Have the agent build the image and roll it out **on their server**.

Phase 8 closes that gap.

## What ships

### Backend

- **`ServerProfile` model** (`app/models/server.py`)
  Stores per-tenant target definitions. Two `target_kind`s:
  - `docker`  — host/port/username + encrypted SSH credentials (private key
    or password) + optional `docker_socket`.
  - `kubeconfig` — encrypted full kubeconfig YAML + `k8s_namespace` +
    optional `k8s_context`.
  All secrets are encrypted with the per-tenant Fernet key (`MASTER_KEK +
  tenant_id`) via `app/core/secrets.py`.

- **Connectors** (`app/integrations/targets/`)
  - `ssh_docker.py`
    - `SSHTarget` dataclass + lazy paramiko connection (Ed25519/RSA/ECDSA).
    - `run_command`, `upload_text` (via SFTP).
    - `health_check` — runs `docker version`.
    - `deploy_compose` — uploads `docker-compose.yml` + `.env` to
      `/opt/ai-devops/{tenant_slug}/{app_name}/` and runs
      `docker compose pull && up -d --remove-orphans && ps`.
    - `render_default_compose` — single-service template with healthcheck.
  - `kubeconfig.py`
    - `K8sTarget` dataclass; shells out to `kubectl` with a temp kubeconfig
      file (auto-deleted) for maximum compatibility.
    - `health_check` (`kubectl version --short`).
    - `apply_manifest`, `wait_rollout`, `fetch_logs`.
    - `render_default_manifest` — Deployment + Service with rolling update,
      readiness probe and resource requests/limits.

- **Service helper** (`app/services/server_target.py`)
  - `encrypt_field(tenant_id, plaintext)` — wrapper around the per-tenant
    Fernet encrypt.
  - `to_ssh_target(profile, tenant_id)` / `to_k8s_target(...)` — decrypt and
    build a connector dataclass.
  - `health_check(profile, tenant_id)` — async health probe.
  - `update_health(session, profile, tenant_id)` — runs `health_check` and
    persists `last_health_status` / `last_health_message` / `last_health_at`.

- **DeployAgent v2** (`app/agents/deploy.py`)
  Now branches on `inp["server_profile_id"]`:
  - `docker` → render compose, ship to host over SSH, `docker compose up -d`.
  - `kubeconfig` → `kubectl apply` + `kubectl rollout status`.
  - No profile → legacy in-cluster Job (unchanged).
  Logs from the connector are persisted on the deployment row exactly like
  the old in-cluster path, so the existing `/environments` log viewer Just
  Works.

- **Endpoints** (`app/api/v1/endpoints/servers.py`, prefix `/v1`)
  - `GET    /servers`               — list (viewer)
  - `GET    /servers/{id}`          — detail (no secrets) (viewer)
  - `POST   /servers`               — create (admin)
  - `PATCH  /servers/{id}`          — update; only re-encrypts when secret
                                      fields are present (admin)
  - `DELETE /servers/{id}`          — admin
  - `POST   /servers/{id}/test`     — runs health probe + persists (admin)
  - `POST   /servers/{id}/deploy`   — spawns a deploy `AgentRun` against the
                                      target (admin)

- **Schema additions** (`app/services/tenant_provisioning.py`)
  - New `server_profiles` table per tenant schema.
  - `deployments.server_profile_id UUID` (nullable) and
    `environments.server_profile_id UUID` — both backfilled with
    `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` so existing tenants migrate
    automatically.

### Frontend

- **`/servers`** — manage Docker hosts and Kubernetes clusters; per-row
  health pill + Test button + Delete.
- **`/environments`** — environment-creation form gained a "Target server"
  picker; deploy form gained an optional override picker. Environment cards
  show the bound target.
- **Nav** — new `Servers` link.

### Dependencies

- Added `paramiko>=3.5.0` to `apps/api/pyproject.toml`. `kubectl` is shelled
  out (no python kubernetes lib added for kubeconfig flow).

## How a customer uses it

1. **Add target** at `/servers`.
   - Docker: paste host, SSH user, private key (or password).
   - Kubernetes: paste full kubeconfig YAML + namespace.
2. Click **Test** — agent probes `docker version` / `kubectl version`. The
   row shows `ok` (green) or `failed` (red) with the error message.
3. **Bind to environment** at `/environments` → pick the server in the
   "Target server" dropdown when creating the environment (or override
   per-deployment in the trigger-deploy form).
4. **Trigger a deploy** as before. DeployAgent loads the bound profile,
   decrypts secrets, and rolls out on the customer's infrastructure.

## Security notes

- All sensitive fields (`private_key`, `password`, `kubeconfig`) are
  encrypted with the per-tenant Fernet key (`MASTER_KEK + tenant_id`) before
  the row is written. They never appear in API responses; the `ServerOut`
  schema exposes only `has_private_key` / `has_password` / `has_kubeconfig`
  booleans.
- SSH connections use `paramiko.AutoAddPolicy` for first-touch convenience —
  for stricter setups, future work can pin `known_hosts` per profile.
- `kubectl` is invoked with a temp kubeconfig file (`mkstemp` → unlink in
  `finally`).

## Future work

- Per-profile `known_hosts` / host key pinning for SSH.
- Pull-based agent (cluster-side daemon) for customers that can't expose
  inbound SSH or kube API.
- Helm chart support alongside the default `Deployment + Service` manifest.
- Multi-replica strategies (canary / blue-green) for the kubeconfig path.

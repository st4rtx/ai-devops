# Phase 5 — DeployAgent

## Goal
Deploy a built artifact to a tenant environment, with strategy choice and a
human-in-the-loop gate for production.

## Architecture

### Models (tenant schema)

- **`environments`** — name, kind (dev/staging/prod), namespace (auto-derived
  from the tenant's K8s namespace), `requires_approval` flag, free-form
  config.
- **`deployments`** — environment_id, optional build_run_id and image/git_ref,
  strategy (rolling | blue_green | canary), status, requested_by, approved_by,
  approved_at, logs, notes, started_at/finished_at.

Bootstrapped in `tenant_provisioning.py` (raw SQL — same approach as the rest
of the tenant tables).

### Agent (`app/agents/deploy.py`)

LangGraph DAG: `plan → apply → verify`.

- **plan** records the planned steps.
- **apply** picks the steps for the chosen strategy and runs them as a single
  Kubernetes Job in the environment's namespace through `k8s_runner.run_job`.
  In dev the job falls back to a local subprocess (same fallback as Phase 4).
- **verify** parses the logs for a `DEPLOY_OK` sentinel and marks the run
  succeeded/failed.

Strategy step bodies are concrete shell commands today — they print human-
readable progress and exit zero. The structure is in place so each step body
can be swapped for real `kubectl apply -f`, Helm, or Argo Rollouts calls
without touching the rest of the pipeline.

### Human-in-the-loop

If the target environment has `requires_approval=True` (always true for
`kind=prod`), creating a deployment leaves it at status `awaiting_approval`
and the agent is **not** enqueued. An admin must `POST /v1/deployments/{id}/approve`
(role gated via `require_role("admin")`) to advance the status to `running`
and submit the agent run. `POST /v1/deployments/{id}/reject` ends the flow.

### Endpoints

```
GET    /v1/environments              — list
POST   /v1/environments              — admin+: create

GET    /v1/deployments               — list (newest first)
GET    /v1/deployments/{id}          — fetch logs + notes
POST   /v1/deployments               — member+: create deployment
POST   /v1/deployments/{id}/approve  — admin+: gate prod deploys
POST   /v1/deployments/{id}/reject   — admin+: cancel a pending deploy
```

### UI

`/environments` shows:
- Two side-by-side forms — create environment + trigger deployment (lets the
  user pick a succeeded build, or supply image/ref directly, plus strategy).
- Environment cards (name, kind, namespace, approval badge).
- Deployments timeline with status pills, inline Approve/Reject buttons that
  only show on `awaiting_approval` rows, and a per-deployment log viewer.

# Phase 4 — BuildTestAgent

## Goal
Run a build and test suite for any tenant repository — automatically when a PR
opens, or on demand from the UI — and surface the result and logs.

## Architecture

### Runner abstraction (`app/services/k8s_runner.py`)

`run_job(tenant_slug, JobSpec)` submits a one-shot Kubernetes Job inside the
tenant's namespace. The job uses an `init_container` (`alpine/git`) to clone
the source, then a single `runner` container runs the user-supplied command in
the cloned workdir.

If the cluster is unreachable (dev/CI), it transparently falls back to a local
subprocess executor. Callers never branch on backend — they get back a
`JobResult` with `exit_code`, `logs`, and `duration_seconds` either way.

Key safety properties:
- Jobs run in the tenant namespace, so the NetworkPolicy from Phase 3 keeps
  one tenant's runners from talking to another's services.
- `ttl_seconds_after_finished=3600` cleans up finished pods automatically.
- `active_deadline_seconds` enforces a hard timeout.
- `backoff_limit=0` so failed jobs do not silently retry.

### Agent (`app/agents/build_test.py`)

LangGraph DAG: `build → test → report`.

- **build** clones the repo into an alpine probe pod first to inspect the file
  list, picks a language profile (`node`/`python`/`go`/`rust`/`generic`), then
  runs the profile's build command in a fresh job.
- **test** reuses the same image and runs the profile's test command.
- **report** classifies the run as `succeeded` if both build and test exited
  zero, otherwise `failed`. A best-effort regex extracts pass/fail counts.

### Models (in tenant schema)

`build_runs` — repository_id, git_ref, pr_number, status, language,
build_exit_code, test_exit_code, tests_passed/failed, build_logs, test_logs,
agent_run_id, timestamps.

The table is bootstrapped by `tenant_provisioning.py` on signup so existing
tenants don't need a migration.

### Endpoints

```
GET    /v1/builds                — list recent build runs
POST   /v1/builds                — member+: trigger a manual build for a repo
GET    /v1/builds/{id}           — fetch full logs for one run
```

### Webhook integration

`POST /v1/webhooks/github` now enqueues both `code_review` and `build_test`
agents in parallel for every PR open/synchronize/reopen/ready_for_review.

### UI

`/builds` shows the run table (status pill, ref, language, pass/fail counts,
summary), a manual trigger form (repo + ref), and an inline log viewer that
opens both build + test logs side-by-side. SSE keeps the table live.

# Phase 2 — CodeReviewAgent end-to-end

This phase ships the first complete agent feature: open a PR on a connected
repository and the AI reviews it automatically.

## What's new

- **Per-tenant secret encryption** (`app/core/secrets.py`) — Fernet keys derived from
  `MASTER_KEK + tenant_id`. Replace with KMS for production.
- **GitHub OAuth flow** — `/integrations/github/authorize` → `/integrations/github/callback`.
  Tokens are encrypted before storage and decrypted only when an agent needs them.
- **Repo linking + webhook installation** — `POST /integrations/github/link` stores the
  repository under a project and installs a `pull_request` webhook on GitHub.
- **Webhook receiver** — `POST /webhooks/github` verifies HMAC signature, finds the
  tenant + repo from query params, creates an `agent_runs` row, and dispatches a Celery
  task.
- **CodeReviewAgent (LangGraph)** — three nodes:
  1. `fetch` — pull PR metadata + unified diff via GitHub REST.
  2. `analyze` — call OpenAI (`DEFAULT_LLM_MODEL`) with a strict-JSON system prompt.
  3. `post` — comment the formatted findings back on the PR.
- **PullRequestReview persistence** — every successful run writes a row visible in
  `/reviews`.
- **SSE event bus** — `GET /events/stream` emits `agent.run.started` / `agent.run.finished`
  per tenant; the dashboard auto-refreshes.
- **Web pages** — `/integrations/github`, `/integrations/github/callback`, `/reviews`,
  plus a top nav.

## Configuration

Add to `apps/api/.env`:

```
MASTER_KEK=<openssl rand -hex 32>
GITHUB_CLIENT_ID=<from your GitHub OAuth app>
GITHUB_CLIENT_SECRET=<...>
GITHUB_OAUTH_REDIRECT_URL=http://localhost:3000/integrations/github/callback
GITHUB_WEBHOOK_SECRET=<openssl rand -hex 24>
APP_PUBLIC_URL=http://localhost:8000   # use a public tunnel (ngrok/cloudflared) for webhook tests
OPENAI_API_KEY=<...>
```

## Manual test (local)

1. Start infra and apps:
   ```bash
   docker compose -f infra/docker/docker-compose.yml up -d postgres redis minio
   cd apps/api && alembic upgrade head && uvicorn app.main:app --reload
   cd apps/web && npm install && npm run dev
   celery -A app.workers.celery_app.celery_app worker --loglevel=info
   ```
2. Register a workspace at <http://localhost:3000/register>.
3. Visit `/integrations/github` and click **Connect GitHub**.
4. Click **Enable AI Review** on a repo. (Webhook needs a public URL — use `cloudflared tunnel --url http://localhost:8000` and set `APP_PUBLIC_URL` accordingly.)
5. Open a PR → the agent runs and posts a review comment within seconds.
6. Watch `/reviews` update live via SSE.

## Open follow-ups

- Replace HKDF-lite tenant keys with real KMS.
- Move webhook state and OAuth state from process memory to Redis.
- Add inline review comments (GitHub Reviews API) instead of single issue comment.
- Stream agent step events (per-node) to the dashboard, not just start/finish.

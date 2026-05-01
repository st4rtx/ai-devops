# Contributing

## Development Workflow

1. Create a feature branch from `main`: `git checkout -b feat/<short-name>`
2. Code, commit with [Conventional Commits](https://www.conventionalcommits.org/) prefixes (`feat:`, `fix:`, `docs:`, `chore:`, `refactor:`).
3. Run lint locally:
   - API: `cd apps/api && ruff check . && pytest -q`
   - Web: `cd apps/web && npm run typecheck`
4. Push and open a PR against `main`.
5. CI must be green before merge.

## Code Style

- **Python**: ruff (line-length 100, py312), type hints, async-first.
- **TypeScript**: strict mode, ESLint default Next config.
- **Commits**: imperative mood, scope optional (`feat(api): add tenant provisioner`).

## Adding a New Agent

1. Create `apps/api/app/agents/<name>.py` extending `StageAgent`.
2. Register it in `apps/api/app/agents/registry.py`.
3. Add it to `SUPPORTED_AGENTS` in `apps/api/app/api/v1/endpoints/agents.py`.
4. Update `docs/agents.md`.

## Migrations

- Platform schema: `cd apps/api && alembic revision --autogenerate -m "..." && alembic upgrade head`
- Tenant schemas: handled programmatically in `app/services/tenant_provisioning.py`.

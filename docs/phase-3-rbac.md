# Phase 3 — Tenant Provisioning & RBAC

## Goals
1. Provision a fully isolated runtime per tenant: dedicated Kubernetes namespace, MinIO/S3 bucket, and per-tenant Fernet key derivation (already from Phase 2).
2. Introduce a role-based access control system with invitations and a team-management UI.

## 3A — Provisioning

When a tenant signs up, after the Postgres schema is created we now also:

- **Kubernetes namespace** `tenant-<slug>`:
  - Created via `app/provisioning/k8s.py::ensure_namespace`.
  - A `default-deny` `NetworkPolicy` is applied so nothing in the tenant namespace can talk cross-tenant.
  - A second `NetworkPolicy` allows traffic only between pods that share the namespace.
  - A `ResourceQuota` caps CPU/memory so a single tenant cannot starve the cluster.
  - If the cluster is unreachable (e.g. local dev), provisioning is a no-op — never fatal.

- **Object-storage bucket** `tenant-<slug>`:
  - Created via `app/provisioning/storage.py::ensure_bucket` against `S3_ENDPOINT_URL` (MinIO in dev, real S3/GCS in prod).
  - All build artifacts, deploy bundles, agent run logs, etc. live exclusively under this bucket.

The `Tenant` model now persists the assigned `namespace` and `bucket` so we never recompute them. Migration: `2026_05_04_0002_tenant_namespace_bucket.py`.

## 3B — RBAC

### Role hierarchy

| role   | level | typical use                      |
|--------|-------|----------------------------------|
| owner  | 40    | tenant creator, billing          |
| admin  | 30    | manage members, integrations, deploys |
| member | 20    | trigger agents, view results     |
| viewer | 10    | read-only                        |

Each higher role implicitly inherits the abilities of the lower ones.

### Enforcement

- The auth middleware decodes the JWT and writes `request.state.roles` (list of role strings the user holds in the active tenant).
- `app/core/rbac.py::require_role(min_role)` returns a `Depends(...)` that 403s if the caller's highest role level is below the required threshold.
- Apply by passing it into the route's `dependencies=[...]` list.

### Invitations

- Admin or owner POSTs `/v1/invitations` with `email + role`. A 7-day random token is generated.
- The recipient submits the token + a password to `POST /v1/invitations/accept`. If the email isn't a registered platform user, an account is created on the spot. A `tenant_membership` row links them to the tenant with the invited role.
- Re-inviting the same email while a non-expired pending invite exists returns the existing record (idempotent).

### Endpoints

```
GET    /v1/members                        — list tenant members
PATCH  /v1/members/{user_id}/role         — admin+: change role (cannot demote owner)
DELETE /v1/members/{user_id}              — admin+: remove member (cannot remove owner)

GET    /v1/invitations                    — list invitations for the active tenant
POST   /v1/invitations                    — admin+: create invitation
POST   /v1/invitations/accept             — public: accept token + register if needed
```

### UI

`/team` (Next.js App Router) shows:
- Invite form (email + role select).
- Member list with inline role editor and remove button (owner row is read-only).
- Pending/accepted invitations table with expiry.

Migration: `2026_05_04_0003_invitations.py`.

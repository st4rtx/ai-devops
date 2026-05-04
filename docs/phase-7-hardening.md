# فاز ۷ — Hardening

این فاز روی production readiness تمرکز داره: audit کامل، SSO سازمانی،
billing با usage tracking، backup/DR per-tenant، تست‌های e2e و سخت‌گیری
امنیتی.

## Audit Log

### میدلویر خودکار

`app/core/security_middleware.py::AuditMiddleware` هر درخواست `POST/PUT/PATCH/DELETE` که با موفقیت تموم بشه رو در جدول `audit_logs` schema همون tenant ثبت می‌کنه:

- `action`: مثلاً `post.projects`, `delete.runbooks`
- `resource_type`: اولین segment بعد از `/api/v1/`
- `payload`: `{method, path, status, ip, ua}`
- `actor_id`: از JWT (`request.state.user_id`)

مسیرهای حساس مثل `/auth/login`, `/auth/register`, `/webhooks/*` فیلتر شدن
تا payloadهای حساس لاگ نشن.

### ثبت دستی

برای رویدادهای دامنه‌محور (مثل `billing.change_plan`، `sso.login`، `backup.run`):

```python
from app.services.audit import record as audit_record
await audit_record(
    tenant_schema=tenant.schema_name,
    actor_id=user.id,
    action="billing.change_plan",
    resource_type="tenant",
    resource_id=str(tenant_id),
    payload={"from": old, "to": new},
)
```

### API + UI

- `GET /v1/audit` با `action`, `resource_type`, `actor_id`, `limit` (admin+)
- `GET /v1/audit/{id}` (admin+)
- صفحه `/audit` با فیلتر و detail view (نمایش JSON کامل payload)

## SSO (OIDC)

هر tenant می‌تونه یک IdP مستقل وصل کنه (Okta, Auth0, Azure AD, Google
Workspace). کانفیگ روی `Tenant.sso_config` به‌صورت JSONB ذخیره میشه.

```
GET  /v1/sso/config              (admin)
PUT  /v1/sso/config              (owner)
GET  /v1/sso/{slug}/login        public — redirect به IdP
GET  /v1/sso/callback            public — exchange + redirect به web
```

جریان:

1. owner صفحه `/settings/sso` رو پر می‌کنه (issuer + client_id + client_secret).
2. کاربر از `/login` روی "Sign in with SSO" → `GET /v1/sso/{slug}/login` → IdP.
3. IdP redirect به `/v1/sso/callback?code=...&state={slug}:nonce`.
4. سرور code رو exchange می‌کنه، email کاربر رو برمی‌داره. اگر کاربر یا
   membership نباشه، خودکار با role `member` ساخته میشه.
5. JWT تولید و کاربر به `WEB_PUBLIC_URL/login/sso?token=...` ریدایرکت میشه.

> ⚠️ این پیاده‌سازی برای production نیاز به امضاسنجی JWT با JWKS داره. در فاز
> فعلی payload بدون امضاسنجی decode میشه — برای SAML/JWT signature واقعی
> `python-jose` یا `authlib` رو wire کنید.

## Billing

سه پلن built-in در `app/services/billing.py::PLANS`:

| Plan | $/mo | agent runs | build min | seats |
|---|---|---|---|---|
| free | 0 | 200 | 300 | 3 |
| team | 99 | 5,000 | 5,000 | 15 |
| enterprise | 499 | unlimited | unlimited | 200 |

### Usage tracking

جدول `usage_events` در tenant schema. هر زمان event‌های قابل شمارش رخ
می‌ده (agent run، build minute، alert ingest)، از سرویس `record_usage`
استفاده می‌شه:

```python
from app.services.billing import record_usage
await record_usage(
    tenant_schema=schema,
    kind="agent_run",
    quantity=1,
    actor_id=user_id,
)
```

### API + UI

- `GET /v1/billing/plans`
- `GET /v1/billing/current` — پلن فعلی + خلاصه usage از اول ماه + over_limit flags
- `POST /v1/billing/change-plan` (owner) — تغییر پلن، با audit log

صفحه `/billing` پلن فعلی، نوار پیشرفت usage برای agent runs / build minutes
/ seats، و کارت‌های پلن قابل سوییچ رو نشون میده.

## Backup / DR per-tenant

`app/services/backup.py::create_backup` یک snapshot از schema tenant با
`pg_dump --schema=...` می‌گیره، gzip می‌کنه، و در bucket
`{BACKUP_BUCKET_PREFIX}{slug}` آپلود می‌کنه (S3/MinIO).

API: `POST /v1/backups/run` (owner) — برمی‌گردونه:

```json
{
  "started_at": "...",
  "finished_at": "...",
  "size_bytes": 12345,
  "location": "s3://backups-acme/acme/2026/05/04T103000Z/schema.sql.gz",
  "schema": "tenant_acme",
  "tenant_bucket": "tenant-acme"
}
```

اگر `pg_dump` موجود نباشه (dev/CI بدون postgres-client) با `size_bytes=0`
graceful برمی‌گرده. restore عمداً endpoint نداره — فقط operator-level.

## Security hardening

سه میدلویر جدید در `app/core/security_middleware.py`:

### `SecurityHeadersMiddleware`

روی هر پاسخ ست می‌کنه:

- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: no-referrer`
- `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload`
- `X-XSS-Protection: 0`
- `Permissions-Policy: geolocation=(), camera=(), microphone=()`

### `RateLimitMiddleware`

sliding window per-key (user_id اگر authenticated باشه، در غیر اینصورت IP).
دو سطح:

- `RATE_LIMIT_PER_MINUTE` (پیش‌فرض ۲۴۰)
- `RATE_LIMIT_BURST` در پنجرهٔ `RATE_LIMIT_BURST_WINDOW` ثانیه (پیش‌فرض ۶۰ در ۵ ثانیه)

روی Limit، 429 با `Retry-After` برمی‌گردونه. `/health`, `/docs` فیلتر شدن.

> برای production multi-worker، storage رو به Redis منتقل کنید (Lua + ZSET).

### `AuditMiddleware`

توضیح بالا.

## تست‌ها

- `tests/conftest.py` — fixture `client` (httpx.AsyncClient) + `registered`
- `tests/test_health.py` — health, security headers, unauthorized routes (بدون DB)
- `tests/test_auth_flow.py` — register + list projects + billing plans + audit (با `RUN_DB_TESTS=1` و Postgres زنده اجرا میشه)

```bash
cd apps/api
pytest                        # smoke only
RUN_DB_TESTS=1 pytest         # full e2e
```

## تنظیمات جدید

| ENV | پیش‌فرض | توضیح |
|---|---|---|
| `WEB_PUBLIC_URL` | http://localhost:3000 | برای SSO redirect |
| `RATE_LIMIT_PER_MINUTE` | 240 | سقف دقیقه‌ای |
| `RATE_LIMIT_BURST` | 60 | سقف کوتاه |
| `RATE_LIMIT_BURST_WINDOW` | 5.0 | پنجرهٔ burst (ثانیه) |
| `BACKUP_BUCKET_PREFIX` | `backups-` | بکت backup هر tenant |

# مدل چندمستأجری

## نیازمندی

هر شرکت‌ مشتری باید یک محیط کاملاً ایزوله داشته باشد. هیچ کاربر، داده، secret، یا workload یک شرکت نباید برای شرکت دیگر قابل‌مشاهده یا دسترسی باشد.

## استراتژی: Schema-per-Tenant + Namespace-per-Tenant

### دیتابیس

- یک دیتابیس Postgres مشترک، اما هر تنانت یک **schema** جدا (`tenant_<uuid_short>`).
- یک schema مرکزی به نام `platform` که فقط شامل:
  - جدول `tenants` (متادیتای شرکت‌ها)
  - جدول `users` (یوزرهای global، مرتبط با تنانت‌ها)
  - جدول `tenant_memberships`
- هر schema تنانت همه جداول دامنه را دارد: `projects`, `repositories`, `pipelines`, `agent_runs`, `audit_logs`, ...
- migrationها با Alembic روی هر schema جداگانه اجرا می‌شوند (template + apply).

### کد (FastAPI)

```python
# Middleware برای resolve کردن tenant از JWT
@app.middleware("http")
async def tenant_middleware(request, call_next):
    token = extract_jwt(request)
    tenant_id = token.tenant_id
    request.state.tenant_schema = f"tenant_{tenant_id}"
    return await call_next(request)

# Session با search_path تنظیم می‌شود
@asynccontextmanager
async def get_db_session(tenant_schema: str):
    async with AsyncSessionLocal() as session:
        await session.execute(text(f'SET search_path TO "{tenant_schema}", platform'))
        yield session
```

### Object Storage

هر تنانت یک bucket مستقل در MinIO/S3 دارد: `tenant-<uuid>`. policyها مانع cross-tenant access می‌شوند.

### Kubernetes

هر تنانت یک namespace: `tenant-<uuid>`. منابع داخل namespace:
- ServiceAccount مخصوص
- NetworkPolicy: deny-all by default، فقط trafficهای مجاز.
- ResourceQuota و LimitRange.
- Secret-های تنانت (encrypted با KMS key مخصوص).

### Secrets

- هر تنانت یک KMS key مستقل (در AWS KMS، GCP KMS، یا Vault).
- secrets با envelope encryption رمز می‌شوند: data key per object، رمزشده با master key تنانت.

### Queue

Celery routing با queue name تنانت‌محور: `tenant-<id>-default`, `tenant-<id>-agents`. Workerها فقط از queue تنانت خودشان مصرف می‌کنند.

## فرایند provision یک تنانت جدید

```
POST /api/v1/admin/tenants
  → ایجاد رکورد در platform.tenants
  → ساخت schema جدید + اجرای همه migrations روی آن
  → ساخت bucket در MinIO
  → ساخت namespace در K8s + apply کردن default manifests
  → ساخت KMS key
  → ساخت اولین کاربر admin برای تنانت
```

این کار به‌صورت Saga انجام می‌شود؛ در صورت شکست هر مرحله، rollback ترتیبی.

## مهاجرت‌ها

هنگام release جدید با schema change:
1. migration روی schema `platform` اجرا.
2. سپس برای هر تنانت در `platform.tenants` به‌صورت موازی (با concurrency limit) migration اجرا.
3. وضعیت در `platform.tenant_migrations` ثبت می‌شود.

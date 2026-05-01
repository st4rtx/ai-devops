# معماری AI-DevOps

## نمای کلی

```
                       ┌─────────────────────────────────┐
                       │     Next.js Web Dashboard       │
                       │  (per-tenant subdomain or path) │
                       └───────────────┬─────────────────┘
                                       │ HTTPS + JWT
                       ┌───────────────▼─────────────────┐
                       │        FastAPI Gateway          │
                       │  - Auth (JWT + OAuth)           │
                       │  - Tenant resolution            │
                       │  - RBAC                         │
                       └───┬───────────────┬─────────────┘
                           │               │
            ┌──────────────▼───┐   ┌───────▼────────────┐
            │  Domain Services │   │  Agent Orchestrator │
            │  (CRUD, Audit)   │   │  (LangGraph)        │
            └────────┬─────────┘   └───────┬────────────┘
                     │                     │
                     │                     ├──> Plan Agent
                     │                     ├──> Code Agent
                     │                     ├──> Build/Test Agent
                     │                     ├──> Release Agent
                     │                     ├──> Deploy Agent
                     │                     ├──> Operate Agent
                     │                     ├──> Monitor Agent
                     │                     └──> Feedback Agent
                     │
        ┌────────────▼───────────────────────────────────┐
        │  PostgreSQL (schema-per-tenant)  │   Redis     │
        │  MinIO (per-tenant bucket)       │   Celery    │
        └──────────────────────────────────────────────┘
                     │
        ┌────────────▼─────────────────┐
        │  Per-Tenant K8s Namespace    │
        │  (workloads, runners, etc.)  │
        └──────────────────────────────┘
```

## اصول طراحی

1. **ایزولیشن کامل بین مستأجرها** — schema، namespace، secret، storage bucket، و queue همگی per-tenant.
2. **ایجنت‌ها به‌عنوان شهروند درجه‌اول** — هر کار سنگین یا تصمیم‌محور به یک ایجنت می‌رود، نه به کد procedural.
3. **همه‌چیز قابل audit** — هر اقدام ایجنت در جدول `agent_runs` با input/output ثبت می‌شود.
4. **Async by default** — کارهای طولانی به Celery می‌روند؛ UI از طریق WebSocket/SSE وضعیت را می‌گیرد.
5. **Cloud-agnostic** — رابط‌های مشخص برای K8s و object storage تا بتوان روی AWS/GCP/Azure/on-prem اجرا کرد.

## مرزهای امنیتی

- **سطح ۱: Application** — middleware در FastAPI تنانت را از JWT استخراج و به session DB تزریق می‌کند (`SET search_path TO tenant_xxx`). هیچ کوئری بدون tenant context اجرا نمی‌شود.
- **سطح ۲: Database** — هر تنانت یک schema مستقل دارد. role دیتابیس فقط به همان schema دسترسی دارد.
- **سطح ۳: Infrastructure** — workloadهای ایجنت در namespace جدای K8s با NetworkPolicy و ResourceQuota اجرا می‌شوند.
- **سطح ۴: Secrets** — هر تنانت یک KMS key مستقل دارد (envelope encryption).

## جریان یک درخواست نمونه

سناریو: یوزر شرکت Acme می‌خواهد یک PR را review کند.

1. کاربر در داشبورد روی "Run Code Review" کلیک می‌کند.
2. Frontend درخواست `POST /api/v1/agents/code-review/runs` با JWT می‌فرستد.
3. Auth middleware → tenant_id را resolve می‌کند → `SET search_path`.
4. Service یک رکورد `AgentRun` می‌سازد و یک Celery task enqueue می‌کند.
5. Worker در namespace تنانت بالا می‌آید، LangGraph workflow را اجرا می‌کند.
6. ایجنت با GitHub API (با credential تنانت) PR را می‌خواند، تحلیل می‌کند، و کامنت می‌گذارد.
7. نتیجه در DB ذخیره می‌شود، WebSocket به frontend سیگنال می‌دهد.
8. کاربر نتیجه را می‌بیند.

## منابع تکمیلی

- [مدل چندمستأجری](multi-tenancy.md)
- [طراحی ایجنت‌ها](agents.md)
- [نقشه راه](roadmap.md)

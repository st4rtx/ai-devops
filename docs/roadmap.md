# نقشه راه

## فاز ۱ — اسکلت پایه ✅ (در حال انجام)

- [x] ساختار monorepo
- [x] داکیومنت معماری
- [ ] Backend FastAPI با auth و tenant middleware
- [ ] Frontend Next.js با login/signup و داشبورد خالی
- [ ] اسکلت LangGraph + یک ایجنت نمونه
- [ ] docker-compose برای dev محلی

## فاز ۲ — Tenant Provisioning + هسته داده

- [ ] جریان signup شرکت → ایجاد schema/namespace/bucket
- [ ] صفحه تنظیمات شرکت
- [ ] مدیریت کاربران و RBAC
- [ ] اتصال GitHub/GitLab به‌عنوان source

## فاز ۲ — CodeReviewAgent end-to-end ✅

- [x] رمزنگاری per-tenant سکرت‌ها
- [x] OAuth GitHub + ذخیره توکن رمزشده
- [x] webhook GitHub با تأیید امضا
- [x] CodeReviewAgent با LangGraph + LLM واقعی
- [x] SSE برای real-time updates
- [x] صفحات Integrations و Reviews

## فاز ۳ — Provisioning کامل + RBAC ✅

- [x] namespace جدا K8s + NetworkPolicy + ResourceQuota به ازای هر تنانت
- [x] bucket MinIO/S3 به ازای هر تنانت
- [x] نقش‌ها (owner/admin/member/viewer) + `require_role`
- [x] دعوت‌نامه با توکن و قبول
- [x] صفحه `/team` برای مدیریت کاربران

## فاز ۴ — BuildTestAgent ✅

- [x] runner K8s با fallback لوکال در dev/CI
- [x] LangGraph: build → test → report
- [x] اجرای خودکار روی PR (webhook)
- [x] صفحه `/builds` با لاگ لایو

## فاز ۵ — DeployAgent ✅

- [x] استراتژی rolling / blue-green / canary
- [x] human-in-the-loop برای محیط prod
- [x] صفحه `/environments`

## فاز ۶ — Operate / Monitor ✅

- [x] اتصال Prometheus + Loki (با fallback synthetic در dev)
- [x] MonitorAgent با alert routing و dedup بر اساس fingerprint
- [x] IncidentAgent با اجرای runbook روی namespace هر tenant
- [x] notifier برای Slack و باز کردن GitHub issue
- [x] صفحات `/monitoring` و `/incidents`

## فاز ۷ — Hardening ✅

- [x] AuditMiddleware خودکار + سرویس audit + صفحه `/audit`
- [x] SSO (OIDC) per-tenant + صفحه `/settings/sso`
- [x] Billing: سه پلن، usage tracking، صفحه `/billing`
- [x] Backup/DR per-tenant (`pg_dump` schema → S3/MinIO)
- [x] SecurityHeaders + RateLimit middleware
- [x] تست‌های e2e (smoke + DB)

## فاز ۸ — BYO Targets (Docker → K8s) ✅

- [x] مدل `ServerProfile` با credentialهای رمزشده per-tenant
- [x] کانکتور Docker روی SSH (paramiko + `docker compose up -d`)
- [x] کانکتور Kubernetes خارجی با kubeconfig (`kubectl apply` + `rollout status`)
- [x] DeployAgent v2 — انتخاب target بر اساس `server_profile_id`
- [x] endpointهای `/v1/servers` (CRUD + test + deploy)
- [x] صفحه `/servers` و picker در `/environments`
- [x] داکیومنت `phase-8-byo-targets.md`

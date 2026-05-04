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

## فاز ۳ — Provisioning کامل + RBAC

- [ ] namespace جدا K8s + bucket MinIO به ازای هر تنانت
- [ ] صفحه مدیریت کاربران تنانت
- [ ] دعوت کاربر و نقش‌ها (owner/admin/member/viewer)

## فاز ۴ — چرخه CI/CD

- [ ] BuildTestAgent با runner
- [ ] DeployAgent با K8s
- [ ] صفحه pipeline در UI

## فاز ۵ — Operate / Monitor

- [ ] اتصال Prometheus/Loki
- [ ] MonitorAgent با alert routing
- [ ] IncidentAgent با runbook execution

## فاز ۶ — Hardening

- [ ] تست‌های end-to-end
- [ ] audit logging کامل
- [ ] SSO (SAML/OIDC)
- [ ] billing
- [ ] backup/DR per-tenant

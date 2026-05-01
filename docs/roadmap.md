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

## فاز ۳ — اولین ایجنت end-to-end (Code Review)

- [ ] CodeReviewAgent کامل
- [ ] webhook GitHub
- [ ] نمایش run history و کامنت‌ها در UI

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

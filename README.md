# AI-DevOps Platform

پلتفرم چندمستأجری برای اجرای کامل چرخه DevOps با ایجنت‌های هوش مصنوعی.

شرکت‌ها می‌توانند ثبت‌نام کنند، یک محیط کاملاً ایزوله بسازند، و کل چرخه DevOps خود را — از Plan تا Monitor — به ایجنت‌های AI بسپارند.

## ویژگی‌های کلیدی

- **چندمستأجری امن**: هر شرکت یک schema جدای دیتابیس، namespace جدای Kubernetes، و کلیدهای رمزنگاری مستقل دارد. هیچ داده‌ای بین مشتریان به اشتراک گذاشته نمی‌شود.
- **چرخه کامل DevOps**: Plan → Code → Build → Test → Release → Deploy → Operate → Monitor → Feedback
- **معماری ایجنتیک**: ایجنت‌های مبتنی بر LangGraph که با هم یا مستقل کار می‌کنند.
- **اپ تحت وب**: داشبورد Next.js برای مدیریت تمام جنبه‌ها بدون نیاز به CLI.

## استک فنی

| لایه | فناوری |
|------|--------|
| Frontend | Next.js 14 (App Router) + TypeScript + Tailwind + shadcn/ui |
| Backend API | FastAPI (Python 3.12) + SQLAlchemy 2.0 + Alembic |
| Agents | LangGraph + LangChain + (OpenAI / Anthropic / Local) |
| Workers | Celery + Redis |
| DB | PostgreSQL 16 (schema-per-tenant) |
| Cache/Queue | Redis 7 |
| Object Storage | MinIO (S3-compatible) |
| Container | Docker / Kubernetes |
| IaC | Terraform |

## ساختار پروژه

```
ai-devops/
├── apps/
│   ├── api/            # FastAPI backend
│   └── web/            # Next.js frontend
├── packages/
│   └── agents/         # LangGraph agents (Plan, Code, Build, ...)
├── infra/
│   ├── docker/         # docker-compose, Dockerfiles
│   ├── k8s/            # Helm charts, manifests
│   └── terraform/      # Cloud infra
├── docs/               # Architecture, ADRs, runbooks
└── scripts/            # Dev tooling
```

## شروع سریع (Local Dev)

```bash
# پیش‌نیاز: Docker, docker-compose, Node 20+, Python 3.12+, pnpm
git clone https://github.com/st4rtx/ai-devops.git
cd ai-devops

# راه‌اندازی سرویس‌ها
docker compose -f infra/docker/docker-compose.yml up -d

# Backend
cd apps/api
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload

# Frontend
cd apps/web
pnpm install
pnpm dev
```

سپس به <http://localhost:3000> بروید.

## مستندات

- [معماری کلی](docs/architecture.md)
- [مدل چندمستأجری](docs/multi-tenancy.md)
- [طراحی ایجنت‌ها](docs/agents.md)
- [نقشه راه](docs/roadmap.md)

## وضعیت پروژه

🚧 در حال توسعه — فاز ۱ (اسکلت پایه)

## مجوز

Proprietary © 2026 — All rights reserved.

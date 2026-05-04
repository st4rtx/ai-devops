# فاز ۶ — Operate / Monitor

این فاز چرخهٔ Day-2 رو می‌بنده: متریک، لاگ، هشدار، Incident و runbook.
همهٔ مسیر روی **مرز tenant** اجرا میشه — یعنی:

- متریک‌ها فقط روی namespace همون tenant کوئری میشن.
- runbook‌ها فقط داخل namespace همون tenant اجرا میشن.
- هشدارها در schema همون tenant ذخیره میشن.

## معماری

```
Prometheus → /v1/alerts/ingest → MonitorAgent (LangGraph)
                                   ├─ persist Alert (dedup by fingerprint)
                                   ├─ open / update Incident
                                   ├─ match Runbook (regex labels)
                                   ├─ Slack notify
                                   └─ auto_run flag → IncidentAgent
                                                       ├─ load runbook
                                                       ├─ execute via k8s_runner
                                                       └─ update incident.runbook_status
```

## کلاینت‌های observability

- `app/observability/prometheus.py` — `query_range`, `alerts`. اگر `PROMETHEUS_URL` ست نشده باشه، یک سری زمانی synthetic برمی‌گردونه تا UI بدون backend هم کار کنه.
- `app/observability/loki.py` — `search_logs` با LogQL. در dev یک نمونه لاگ ساختگی برمی‌گردونه.
- `app/observability/notifier.py` — `send_slack` و `open_github_issue`.

تنظیمات (همه اختیاری):

```env
PROMETHEUS_URL=http://prometheus.observability.svc:9090
LOKI_URL=http://loki.observability.svc:3100
ALERTMANAGER_URL=http://alertmanager.observability.svc:9093
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
```

## مدل‌ها (per-tenant schema)

- **Alert** — یک رخداد از Prometheus/Alertmanager.
  - فیلد کلیدی `fingerprint` برای dedup.
  - وضعیت‌ها: `firing`, `resolved`.
- **Runbook** — مجموعه‌ای از مراحل (`steps: [{name, command, args}]`) که `match` (نگاشت لیبل → regex) داره.
- **Incident** — تجمیع چند alert مرتبط:
  - `status`: `open` → `acknowledged` → `resolved`.
  - `runbook_status`: `running` / `succeeded` / `failed` / `skipped`.
  - `timeline: [{at, kind, message}]` و `runbook_logs`.

جدول‌ها در `tenant_provisioning.py` با raw SQL ساخته میشن — ترتیب FK رعایت شده: `runbooks` → `incidents` → `alerts`.

## MonitorAgent

`app/agents/monitor.py` (LangGraph: `ingest → route`):

1. alert رو در tenant ذخیره می‌کنه (با dedup).
2. اگر incident بازی برای این name + severity هست استفاده می‌کنه، در غیر اینصورت یکی می‌سازه.
3. روی Runbook‌های موجود حلقه می‌زنه و اولین matchِ regex روی labels رو می‌بنده به incident.
4. Slack رو notify می‌کنه و اگر critical بود issue باز می‌کنه.
5. اگر runbook انتخاب شد و severity = critical، فلگ `auto_run=True` می‌ذاره.

## IncidentAgent

`app/agents/incident.py` (LangGraph: `load → execute → finalize`):

- مراحل runbook رو از طریق `k8s_runner` در namespace همون tenant اجرا می‌کنه.
- لاگ هر مرحله رو append می‌کنه به `incident.runbook_logs`.
- اگر همهٔ مراحل با sentinel `RUNBOOK_OK` تمام شدن، incident به `resolved` میره.
- در صورت شکست، `runbook_status=failed` و incident باز می‌مونه.

## Auto-chain monitor → incident

در `app/workers/tasks.py`:

> وقتی AgentRun از نوع `monitor` به وضعیت `succeeded` رسید و خروجی‌اش `auto_run=True` با `incident_id` و `runbook_id` داشت، یک AgentRun از نوع `incident` ساخته و `run_agent_task.delay()` صدا زده میشه.

این یعنی critical alert → automatically runbook اجرا میشه بدون دخالت کاربر.

## API

| Method | Path | Role |
|---|---|---|
| GET | `/v1/metrics?query=...&minutes=60` | viewer |
| GET | `/v1/metrics/live-alerts` | viewer |
| GET | `/v1/logs?query=...&minutes=60&limit=200` | viewer |
| GET | `/v1/runbooks` | viewer |
| POST | `/v1/runbooks` | admin |
| PATCH | `/v1/runbooks/{id}` | admin |
| DELETE | `/v1/runbooks/{id}` | admin |
| GET | `/v1/alerts` | viewer |
| POST | `/v1/alerts/ingest` | viewer (Alertmanager webhook) |
| GET | `/v1/incidents` | viewer |
| GET | `/v1/incidents/{id}` | viewer |
| POST | `/v1/incidents/{id}/ack` | member |
| POST | `/v1/incidents/{id}/resolve` | member |
| POST | `/v1/incidents/{id}/run-runbook` | admin |

## UI

- **`/monitoring`** — چهار پنل sparkline (request rate, 5xx, CPU, memory)، جدول live alerts، جستجوی لاگ، CRUD runbook، و دکمهٔ "Push demo alert" برای تست end-to-end در dev.
- **`/incidents`** — لیست با فیلتر وضعیت، detail view با timeline + runbook logs + دکمه‌های Acknowledge / Resolve / Run runbook. هر ۵ ثانیه auto-refresh.

## فرمت Runbook match

```json
{
  "match": {
    "alertname": "HighErrorRate",
    "severity": "warning|critical"
  },
  "steps": [
    {"name": "restart-pod", "command": "kubectl", "args": ["rollout", "restart", "deploy/api"]}
  ]
}
```

مقادیر روی labels alert با `re.search` چک میشن. همهٔ key‌ها باید match کنن.

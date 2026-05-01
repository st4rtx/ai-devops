# طراحی ایجنت‌ها

## مدل کلی

از **LangGraph** برای ساخت ایجنت‌ها استفاده می‌کنیم. هر ایجنت یک گراف stateful است که از چند Node تشکیل شده.

سه دسته ایجنت داریم:

### ۱. ایجنت‌های مرحله‌ای (Stage Agents)

به ازای هر مرحله از چرخه DevOps:

| ایجنت | ورودی | خروجی | ابزارها |
|-------|-------|-------|---------|
| **PlannerAgent** | feature request, codebase context | epic + tasks در tracker | Jira/Linear/Internal |
| **CoderAgent** | task, repo | PR با کد | GitHub API, codex |
| **BuildTestAgent** | PR/commit | build artifact + test report | CI runner, Docker |
| **ReleaseAgent** | artifact + version policy | release note + tagged build | semver, GitHub Releases |
| **DeployAgent** | release + env | deployment روی K8s/cloud | kubectl, Helm, Terraform |
| **OperateAgent** | runtime events | runbook execution / scaling | K8s API, cloud SDK |
| **MonitorAgent** | metrics, logs, traces | alert + RCA draft | Prometheus, Loki, Tempo |
| **FeedbackAgent** | incidents, user input | retro + improvement tasks | aggregator |

### ۲. ایجنت‌های متقاطع (Cross-cutting Agents)

| ایجنت | کاربرد |
|-------|--------|
| **CodeReviewAgent** | review روی هر PR |
| **SecurityAgent** | اسکن SAST/SCA/secret detection |
| **DocsAgent** | تولید/بروزرسانی داکیومنت |
| **CostAgent** | تحلیل و توصیه کاهش هزینه |
| **IncidentAgent** | پاسخ به incident با runbook |

### ۳. ایجنت ارکستراتور (Orchestrator)

یک super-agent که ایجنت‌های دیگر را به هم متصل می‌کند. مثلاً:

```
"deploy feature X to staging"
  → Planner → Coder → BuildTest → Release → Deploy
  (با human-in-the-loop در نقاط حساس)
```

## ساختار یک ایجنت در LangGraph

```python
from langgraph.graph import StateGraph, END
from typing import TypedDict, Annotated

class AgentState(TypedDict):
    tenant_id: str
    input: dict
    plan: list[str]
    actions_taken: list[dict]
    result: dict | None
    error: str | None

def build_coder_agent():
    g = StateGraph(AgentState)
    g.add_node("understand", understand_task)
    g.add_node("plan", plan_changes)
    g.add_node("write_code", write_code)
    g.add_node("self_review", self_review)
    g.add_node("open_pr", open_pull_request)

    g.set_entry_point("understand")
    g.add_edge("understand", "plan")
    g.add_edge("plan", "write_code")
    g.add_edge("write_code", "self_review")
    g.add_conditional_edges("self_review",
        lambda s: "open_pr" if s["result"]["passed"] else "write_code")
    g.add_edge("open_pr", END)
    return g.compile(checkpointer=postgres_checkpointer)
```

## نکات کلیدی

- **Checkpointer**: همه ایجنت‌ها از Postgres checkpointer استفاده می‌کنند تا در صورت crash، از نقطه آخر ادامه دهند.
- **Human-in-the-loop**: نقاط حساس (deploy production، delete infra) با interrupt متوقف می‌شوند تا کاربر تأیید کند.
- **Tool isolation**: هر ابزار (GitHub، K8s، AWS) credential تنانت را از Secret Manager می‌خواند، نه از env global.
- **Audit**: هر state transition در `agent_runs` و `agent_steps` ثبت می‌شود.
- **Cost tracking**: token usage هر LLM call با تنانت تگ می‌شود.

## انتخاب مدل

- پیش‌فرض: GPT-4o / Claude Sonnet 4
- برای کارهای ساده: GPT-4o-mini یا Claude Haiku
- برای محیط air-gapped: Llama 3.1 70B یا DeepSeek-Coder روی self-hosted vLLM

انتخاب مدل per-tenant config می‌شود.

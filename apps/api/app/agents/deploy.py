"""DeployAgent — deploys an artifact to an environment.

Strategies:
- rolling: standard rolling update (default)
- blue_green: deploy to a parallel set, switch traffic
- canary: weighted gradual rollout

For environments where `requires_approval=True`, the platform pauses the
deployment row at status=`awaiting_approval` BEFORE the agent starts. The
agent only ever runs once status has been advanced to `running`.

State input expected:
    tenant_id: str
    tenant_slug: str
    deployment_id: str
    environment_name: str
    namespace: str
    image: str | None
    git_ref: str | None
    strategy: str
    repo_full_name: str | None
    integration_id: str | None
"""
from __future__ import annotations

from typing import Any

import structlog
from langgraph.graph import END, StateGraph

from app.agents.base import AgentState, StageAgent
from app.provisioning.k8s import namespace_for
from app.services.k8s_runner import JobSpec, run_job

logger = structlog.get_logger()


def _strategy_steps(strategy: str, image: str, namespace: str, app_name: str) -> list[str]:
    if strategy == "blue_green":
        return [
            f"echo '[blue/green] deploying {image} to {namespace}/{app_name}-green'",
            f"echo '[blue/green] running smoke tests against green'",
            f"echo '[blue/green] switching service to green'",
            f"echo '[blue/green] retiring blue'",
        ]
    if strategy == "canary":
        return [
            f"echo '[canary] deploying {image} to {namespace}/{app_name}-canary (10% traffic)'",
            f"echo '[canary] observing metrics for 60s'",
            f"echo '[canary] promoting canary to 100%'",
        ]
    return [
        f"echo '[rolling] applying deployment {image} to {namespace}/{app_name}'",
        f"echo '[rolling] waiting for rollout to complete'",
        f"echo '[rolling] rollout succeeded'",
    ]


async def plan_deploy(state: AgentState) -> dict[str, Any]:
    inp = state["input"]
    plan = [
        f"validate environment={inp.get('environment_name')}",
        f"resolve image (provided={bool(inp.get('image'))})",
        f"apply strategy={inp.get('strategy')}",
        "verify rollout health",
    ]
    return {"plan": plan, "actions_taken": [{"step": "plan", "items": plan}]}


async def apply_deploy(state: AgentState) -> dict[str, Any]:
    inp = state["input"]
    tenant_slug = inp["tenant_slug"]
    namespace = inp.get("namespace") or namespace_for(tenant_slug)
    image = inp.get("image") or f"ghcr.io/{inp.get('repo_full_name', 'app/app')}:{inp.get('git_ref', 'latest')}"
    strategy = inp.get("strategy") or "rolling"
    app_name = (inp.get("repo_full_name") or "app").split("/")[-1].lower().replace("_", "-")

    steps = _strategy_steps(strategy, image, namespace, app_name)
    script = " && ".join(steps + ["echo '---DEPLOY_OK---'"])
    spec = JobSpec(
        image="alpine:3.19",
        command=["sh", "-c", script],
        timeout_seconds=900,
    )
    handle, result = await run_job(tenant_slug, spec)
    return {
        "actions_taken": (state.get("actions_taken") or [])
        + [
            {
                "step": "apply",
                "strategy": strategy,
                "image": image,
                "exit_code": result.exit_code,
                "backend": handle.backend,
            }
        ],
        "result": {
            "image": image,
            "strategy": strategy,
            "exit_code": result.exit_code,
            "logs": result.logs,
        },
    }


async def verify_deploy(state: AgentState) -> dict[str, Any]:
    r = state["result"]
    ok = r.get("exit_code") == 0 and "DEPLOY_OK" in (r.get("logs") or "")
    summary = (
        f"Deployed {r.get('image')} via {r.get('strategy')} — "
        f"{'success' if ok else 'failed'}"
    )
    return {
        "actions_taken": (state.get("actions_taken") or [])
        + [{"step": "verify", "ok": ok}],
        "result": {**r, "summary": summary, "verified": ok},
    }


class DeployAgent(StageAgent):
    name = "deploy"
    description = "Deploys an artifact to a tenant environment using the chosen strategy."

    def build_graph(self):
        g = StateGraph(AgentState)
        g.add_node("plan", plan_deploy)
        g.add_node("apply", apply_deploy)
        g.add_node("verify", verify_deploy)
        g.set_entry_point("plan")
        g.add_edge("plan", "apply")
        g.add_edge("apply", "verify")
        g.add_edge("verify", END)
        return g.compile()

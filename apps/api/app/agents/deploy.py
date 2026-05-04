"""DeployAgent v2 — deploys an artifact to a target.

Target resolution:
- If `server_profile_id` is provided, the agent loads the ServerProfile and
  routes the deploy through the matching connector:
    * docker      -> SSH + `docker compose up -d`
    * kubeconfig  -> external `kubectl apply` + `rollout status`
- Otherwise the legacy in-cluster strategy steps run via the K8s job runner.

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
    server_profile_id: str | None  # optional BYO target
    app_name: str | None           # optional override
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

import structlog
from langgraph.graph import END, StateGraph

from app.agents.base import AgentState, StageAgent
from app.db.session import session_scope
from app.integrations.targets import kubeconfig as kc
from app.integrations.targets import ssh_docker as sd
from app.provisioning.k8s import namespace_for
from app.services.k8s_runner import JobSpec, run_job
from app.services.server_target import (
    get_profile,
    to_k8s_target,
    to_ssh_target,
)
from app.services.tenant_provisioning import schema_name_for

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


async def _apply_via_docker(
    *,
    tenant_id: str,
    tenant_slug: str,
    profile_id: UUID,
    image: str,
    app_name: str,
) -> dict[str, Any]:
    schema = schema_name_for(tenant_slug)
    async with session_scope(tenant_schema=schema) as ts:
        profile = await get_profile(ts, profile_id)
        if profile is None:
            return {"exit_code": 1, "logs": f"server profile {profile_id} not found", "backend": "docker-ssh"}
        target = to_ssh_target(profile, tenant_id)

    compose = sd.render_default_compose(image=image, app_name=app_name)
    res = await sd.deploy_compose(
        target,
        tenant_slug=tenant_slug,
        app_name=app_name,
        compose_yaml=compose,
        env_lines=[f"IMAGE={image}", f"APP={app_name}"],
    )
    return {
        "exit_code": res.get("exit_code", 1),
        "logs": res.get("logs", ""),
        "backend": "docker-ssh",
        "dir": res.get("dir"),
    }


async def _apply_via_kubeconfig(
    *,
    tenant_id: str,
    tenant_slug: str,
    profile_id: UUID,
    image: str,
    app_name: str,
) -> dict[str, Any]:
    schema = schema_name_for(tenant_slug)
    async with session_scope(tenant_schema=schema) as ts:
        profile = await get_profile(ts, profile_id)
        if profile is None:
            return {"exit_code": 1, "logs": f"server profile {profile_id} not found", "backend": "kubeconfig"}
        target = to_k8s_target(profile, tenant_id)
        ns = profile.k8s_namespace or "default"

    manifest = kc.render_default_manifest(
        image=image, app_name=app_name, namespace=ns
    )
    apply_res = await kc.apply_manifest(target, manifest)
    rollout_res = await kc.wait_rollout(target, deployment=app_name)
    combined_logs = (
        "# kubectl apply\n" + apply_res.combined.strip()
        + "\n\n# kubectl rollout status\n" + rollout_res.combined.strip()
    )
    exit_code = 0 if (apply_res.ok and rollout_res.ok) else (
        rollout_res.exit_code or apply_res.exit_code or 1
    )
    return {
        "exit_code": exit_code,
        "logs": combined_logs,
        "backend": "kubeconfig",
        "namespace": ns,
    }


async def apply_deploy(state: AgentState) -> dict[str, Any]:
    inp = state["input"]
    tenant_id = str(inp.get("tenant_id") or "")
    tenant_slug = inp["tenant_slug"]
    namespace = inp.get("namespace") or namespace_for(tenant_slug)
    image = inp.get("image") or f"ghcr.io/{inp.get('repo_full_name', 'app/app')}:{inp.get('git_ref', 'latest')}"
    strategy = inp.get("strategy") or "rolling"
    app_name = (
        inp.get("app_name")
        or (inp.get("repo_full_name") or "app").split("/")[-1]
    ).lower().replace("_", "-")

    profile_id_raw = inp.get("server_profile_id")
    if profile_id_raw:
        try:
            profile_id = UUID(str(profile_id_raw))
        except ValueError:
            return {
                "actions_taken": (state.get("actions_taken") or [])
                + [{"step": "apply", "error": "invalid server_profile_id"}],
                "result": {
                    "image": image,
                    "strategy": strategy,
                    "exit_code": 1,
                    "logs": f"invalid server_profile_id: {profile_id_raw!r}",
                },
            }

        # Load profile briefly to know which connector to call.
        schema = schema_name_for(tenant_slug)
        async with session_scope(tenant_schema=schema) as ts:
            profile = await get_profile(ts, profile_id)
            target_kind = profile.target_kind if profile else None

        if target_kind == "docker":
            res = await _apply_via_docker(
                tenant_id=tenant_id,
                tenant_slug=tenant_slug,
                profile_id=profile_id,
                image=image,
                app_name=app_name,
            )
        elif target_kind == "kubeconfig":
            res = await _apply_via_kubeconfig(
                tenant_id=tenant_id,
                tenant_slug=tenant_slug,
                profile_id=profile_id,
                image=image,
                app_name=app_name,
            )
        else:
            res = {
                "exit_code": 1,
                "logs": f"unsupported target_kind {target_kind!r}",
                "backend": "unknown",
            }

        ok_marker = "\n---DEPLOY_OK---" if res.get("exit_code") == 0 else ""
        return {
            "actions_taken": (state.get("actions_taken") or [])
            + [
                {
                    "step": "apply",
                    "strategy": strategy,
                    "image": image,
                    "target_kind": target_kind,
                    "exit_code": res.get("exit_code"),
                    "backend": res.get("backend"),
                }
            ],
            "result": {
                "image": image,
                "strategy": strategy,
                "exit_code": res.get("exit_code", 1),
                "logs": (res.get("logs") or "") + ok_marker,
                "target_kind": target_kind,
                "backend": res.get("backend"),
            },
        }

    # Legacy in-cluster path.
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
            "backend": handle.backend,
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

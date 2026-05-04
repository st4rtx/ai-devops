"""Per-tenant Kubernetes namespace provisioning.

In dev/CI the cluster may not be reachable; failures are logged but never
abort the signup transaction.
"""
from __future__ import annotations

import re

import structlog

from app.core.config import settings

logger = structlog.get_logger()


def namespace_for(tenant_slug: str) -> str:
    safe = re.sub(r"[^a-z0-9-]", "-", tenant_slug.lower()).strip("-")
    return f"tenant-{safe}"[:63]


def ensure_namespace(tenant_slug: str) -> str:
    """Create the K8s namespace + default policies. Returns the namespace name."""
    ns = namespace_for(tenant_slug)
    try:
        from kubernetes import client, config  # type: ignore
    except Exception as exc:  # noqa: BLE001
        logger.info("k8s_unavailable", error=str(exc))
        return ns

    try:
        try:
            config.load_incluster_config()
        except Exception:  # noqa: BLE001
            config.load_kube_config()
    except Exception as exc:  # noqa: BLE001
        logger.info("k8s_no_config", error=str(exc))
        return ns

    core = client.CoreV1Api()
    networking = client.NetworkingV1Api()

    try:
        core.read_namespace(name=ns)
    except client.exceptions.ApiException as e:
        if e.status != 404:
            logger.warning("k8s_read_ns_failed", error=str(e))
        try:
            core.create_namespace(
                client.V1Namespace(
                    metadata=client.V1ObjectMeta(
                        name=ns,
                        labels={
                            "app.kubernetes.io/managed-by": "ai-devops-platform",
                            "tenant": tenant_slug,
                        },
                    )
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("k8s_create_ns_failed", error=str(exc))
            return ns

    # Default-deny ingress + allow same-namespace
    try:
        networking.create_namespaced_network_policy(
            namespace=ns,
            body=client.V1NetworkPolicy(
                metadata=client.V1ObjectMeta(name="default-deny"),
                spec=client.V1NetworkPolicySpec(
                    pod_selector=client.V1LabelSelector(),
                    policy_types=["Ingress"],
                    ingress=[
                        client.V1NetworkPolicyIngressRule(
                            _from=[
                                client.V1NetworkPolicyPeer(
                                    namespace_selector=client.V1LabelSelector(
                                        match_labels={"tenant": tenant_slug}
                                    )
                                )
                            ]
                        )
                    ],
                ),
            ),
        )
    except Exception as exc:  # noqa: BLE001
        logger.info("k8s_netpol_skipped", error=str(exc))

    # ResourceQuota
    try:
        core.create_namespaced_resource_quota(
            namespace=ns,
            body=client.V1ResourceQuota(
                metadata=client.V1ObjectMeta(name="tenant-quota"),
                spec=client.V1ResourceQuotaSpec(
                    hard={
                        "requests.cpu": "4",
                        "requests.memory": "8Gi",
                        "limits.cpu": "8",
                        "limits.memory": "16Gi",
                        "pods": "20",
                    }
                ),
            ),
        )
    except Exception as exc:  # noqa: BLE001
        logger.info("k8s_quota_skipped", error=str(exc))

    return ns


def delete_namespace(tenant_slug: str) -> None:
    ns = namespace_for(tenant_slug)
    try:
        from kubernetes import client, config

        try:
            config.load_incluster_config()
        except Exception:
            config.load_kube_config()
        core = client.CoreV1Api()
        core.delete_namespace(name=ns)
    except Exception as exc:  # noqa: BLE001
        logger.warning("k8s_ns_delete_failed", error=str(exc))


__all__ = ["namespace_for", "ensure_namespace", "delete_namespace"]

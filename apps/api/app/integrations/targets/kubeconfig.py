"""External Kubernetes connector via a stored kubeconfig.

We write the kubeconfig to a temporary file and shell out to `kubectl` for
maximum compatibility (apply/rollout/get all work the same way the user is
used to). If `kubectl` is not on PATH the calls fail clearly.
"""
from __future__ import annotations

import asyncio
import os
import shlex
import shutil
import subprocess
import tempfile
from dataclasses import dataclass

import structlog

logger = structlog.get_logger()


@dataclass
class K8sTarget:
    kubeconfig: str  # Raw YAML
    context: str | None = None
    namespace: str | None = None


@dataclass
class CommandResult:
    exit_code: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.exit_code == 0

    @property
    def combined(self) -> str:
        return (self.stdout or "") + ("\n" + self.stderr if self.stderr else "")


def _which_kubectl() -> str | None:
    return shutil.which("kubectl")


async def run_kubectl(
    target: K8sTarget,
    args: list[str],
    *,
    stdin: str | None = None,
    timeout: int = 120,
) -> CommandResult:
    """Run `kubectl args...` against the supplied kubeconfig."""
    bin_path = _which_kubectl()
    if not bin_path:
        return CommandResult(
            exit_code=127,
            stdout="",
            stderr="kubectl not found on PATH on the platform host",
        )

    def _run() -> CommandResult:
        with tempfile.NamedTemporaryFile(
            "w", suffix=".kubeconfig", delete=False
        ) as f:
            f.write(target.kubeconfig)
            path = f.name
        try:
            cmd = [bin_path, "--kubeconfig", path]
            if target.context:
                cmd += ["--context", target.context]
            if target.namespace:
                cmd += ["-n", target.namespace]
            cmd += args
            try:
                proc = subprocess.run(
                    cmd,
                    input=stdin,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
                return CommandResult(
                    exit_code=proc.returncode,
                    stdout=proc.stdout,
                    stderr=proc.stderr,
                )
            except subprocess.TimeoutExpired as exc:
                return CommandResult(
                    exit_code=124,
                    stdout=exc.stdout or "",
                    stderr=(exc.stderr or "") + "\n[timed out]",
                )
        finally:
            try:
                os.unlink(path)
            except Exception:
                pass

    return await asyncio.to_thread(_run)


async def health_check(target: K8sTarget) -> CommandResult:
    """`kubectl version --short` is enough to confirm reachability."""
    return await run_kubectl(target, ["version", "--short"], timeout=15)


def render_default_manifest(
    *,
    image: str,
    app_name: str,
    namespace: str,
    container_port: int = 8080,
    replicas: int = 2,
) -> str:
    safe = app_name.lower().replace("_", "-")
    return f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {safe}
  namespace: {namespace}
  labels:
    app: {safe}
    managed-by: ai-devops
spec:
  replicas: {replicas}
  selector:
    matchLabels:
      app: {safe}
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: {safe}
    spec:
      containers:
        - name: {safe}
          image: {image}
          ports:
            - containerPort: {container_port}
          readinessProbe:
            httpGet:
              path: /health
              port: {container_port}
            initialDelaySeconds: 5
            periodSeconds: 10
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: {safe}
  namespace: {namespace}
  labels:
    app: {safe}
spec:
  selector:
    app: {safe}
  ports:
    - port: 80
      targetPort: {container_port}
  type: ClusterIP
"""


async def apply_manifest(
    target: K8sTarget, manifest_yaml: str, timeout: int = 180
) -> CommandResult:
    return await run_kubectl(
        target,
        ["apply", "-f", "-"],
        stdin=manifest_yaml,
        timeout=timeout,
    )


async def wait_rollout(
    target: K8sTarget, *, deployment: str, timeout_seconds: int = 180
) -> CommandResult:
    return await run_kubectl(
        target,
        [
            "rollout",
            "status",
            f"deploy/{deployment}",
            f"--timeout={timeout_seconds}s",
        ],
        timeout=timeout_seconds + 10,
    )


async def fetch_logs(
    target: K8sTarget, *, deployment: str, tail: int = 200
) -> str:
    res = await run_kubectl(
        target,
        ["logs", f"deploy/{deployment}", f"--tail={tail}"],
        timeout=30,
    )
    return res.combined

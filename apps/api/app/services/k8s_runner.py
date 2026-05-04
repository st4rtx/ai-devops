"""Kubernetes job runner used by build/test/deploy agents.

In dev/CI the cluster may not be reachable; jobs fall back to a local
subprocess executor so the platform can still demo end-to-end.
"""
from __future__ import annotations

import asyncio
import os
import shlex
import shutil
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from typing import AsyncIterator

import structlog

from app.provisioning.k8s import namespace_for

logger = structlog.get_logger()


@dataclass
class JobSpec:
    """Specification for one runner job."""

    image: str
    command: list[str]
    workdir: str = "/workspace"
    env: dict[str, str] = field(default_factory=dict)
    cpu: str = "500m"
    memory: str = "1Gi"
    timeout_seconds: int = 1800
    # Optional repo to clone before running command.
    git_url: str | None = None
    git_ref: str | None = None
    git_token: str | None = None


@dataclass
class JobHandle:
    job_id: str
    namespace: str
    backend: str  # "k8s" or "local"


@dataclass
class JobResult:
    exit_code: int
    logs: str
    duration_seconds: float


class _K8sBackend:
    def __init__(self):
        from kubernetes import client, config  # type: ignore

        try:
            config.load_incluster_config()
        except Exception:
            config.load_kube_config()
        self._batch = client.BatchV1Api()
        self._core = client.CoreV1Api()
        self._client = client

    def submit(self, namespace: str, spec: JobSpec) -> str:
        client = self._client
        job_id = f"run-{uuid.uuid4().hex[:10]}"

        # Optional init container for cloning the repo.
        init_containers = []
        volumes = [client.V1Volume(name="ws", empty_dir=client.V1EmptyDirVolumeSource())]
        volume_mounts = [client.V1VolumeMount(name="ws", mount_path=spec.workdir)]
        if spec.git_url:
            clone_cmd = self._build_clone_cmd(spec)
            init_containers.append(
                client.V1Container(
                    name="clone",
                    image="alpine/git:2.43.0",
                    command=["sh", "-c", clone_cmd],
                    working_dir=spec.workdir,
                    volume_mounts=volume_mounts,
                )
            )

        env = [client.V1EnvVar(name=k, value=v) for k, v in spec.env.items()]
        container = client.V1Container(
            name="runner",
            image=spec.image,
            command=spec.command,
            working_dir=spec.workdir,
            env=env,
            volume_mounts=volume_mounts,
            resources=client.V1ResourceRequirements(
                requests={"cpu": spec.cpu, "memory": spec.memory},
                limits={"cpu": spec.cpu, "memory": spec.memory},
            ),
        )

        job = client.V1Job(
            metadata=client.V1ObjectMeta(name=job_id, labels={"app": "ai-devops-runner"}),
            spec=client.V1JobSpec(
                ttl_seconds_after_finished=3600,
                backoff_limit=0,
                active_deadline_seconds=spec.timeout_seconds,
                template=client.V1PodTemplateSpec(
                    metadata=client.V1ObjectMeta(labels={"job-id": job_id}),
                    spec=client.V1PodSpec(
                        restart_policy="Never",
                        init_containers=init_containers or None,
                        containers=[container],
                        volumes=volumes,
                    ),
                ),
            ),
        )
        self._batch.create_namespaced_job(namespace=namespace, body=job)
        return job_id

    @staticmethod
    def _build_clone_cmd(spec: JobSpec) -> str:
        url = spec.git_url or ""
        ref = spec.git_ref or "main"
        # Use token in URL when provided.
        if spec.git_token and url.startswith("https://"):
            url = url.replace("https://", f"https://x-access-token:{spec.git_token}@")
        return f"git clone --depth 1 --branch {shlex.quote(ref)} {shlex.quote(url)} . || git clone {shlex.quote(url)} ."

    async def wait(self, namespace: str, job_id: str, timeout: int) -> JobResult:
        start = time.time()
        loop = asyncio.get_running_loop()
        while time.time() - start < timeout:
            j = await loop.run_in_executor(
                None, self._batch.read_namespaced_job_status, job_id, namespace
            )
            status = j.status
            if status.succeeded or status.failed:
                exit_code = 0 if status.succeeded else 1
                logs = await loop.run_in_executor(
                    None, self._collect_logs, namespace, job_id
                )
                return JobResult(
                    exit_code=exit_code,
                    logs=logs,
                    duration_seconds=time.time() - start,
                )
            await asyncio.sleep(2.0)
        return JobResult(
            exit_code=124,
            logs="[timeout waiting for job]",
            duration_seconds=time.time() - start,
        )

    def _collect_logs(self, namespace: str, job_id: str) -> str:
        try:
            pods = self._core.list_namespaced_pod(
                namespace=namespace, label_selector=f"job-id={job_id}"
            ).items
            chunks: list[str] = []
            for pod in pods:
                for c in pod.spec.containers:
                    try:
                        log = self._core.read_namespaced_pod_log(
                            name=pod.metadata.name,
                            namespace=namespace,
                            container=c.name,
                            tail_lines=4000,
                        )
                        chunks.append(f"=== {c.name} ===\n{log}")
                    except Exception as exc:  # noqa: BLE001
                        chunks.append(f"=== {c.name}: log read failed: {exc} ===")
            return "\n\n".join(chunks)
        except Exception as exc:  # noqa: BLE001
            return f"[log collection failed: {exc}]"


class _LocalBackend:
    """Fallback for environments without a Kubernetes cluster.

    Clones the repo into a temp dir and runs the command via /bin/sh.
    """

    async def run(self, spec: JobSpec) -> JobResult:
        start = time.time()
        tmp = tempfile.mkdtemp(prefix="aidevops-")
        try:
            if spec.git_url:
                url = spec.git_url
                if spec.git_token and url.startswith("https://"):
                    url = url.replace(
                        "https://", f"https://x-access-token:{spec.git_token}@"
                    )
                ref = spec.git_ref or "main"
                clone = await asyncio.create_subprocess_exec(
                    "git",
                    "clone",
                    "--depth",
                    "1",
                    "--branch",
                    ref,
                    url,
                    tmp,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                )
                clone_logs, _ = await clone.communicate()
                if clone.returncode != 0:
                    return JobResult(
                        exit_code=clone.returncode or 1,
                        logs=(clone_logs or b"").decode(errors="replace"),
                        duration_seconds=time.time() - start,
                    )

            env = {**os.environ, **spec.env}
            cmd = spec.command if isinstance(spec.command, list) else [spec.command]
            shell_cmd = " ".join(shlex.quote(c) for c in cmd)
            proc = await asyncio.create_subprocess_shell(
                shell_cmd,
                cwd=tmp,
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            try:
                stdout, _ = await asyncio.wait_for(
                    proc.communicate(), timeout=spec.timeout_seconds
                )
            except asyncio.TimeoutError:
                proc.kill()
                return JobResult(
                    exit_code=124,
                    logs="[local runner timed out]",
                    duration_seconds=time.time() - start,
                )
            return JobResult(
                exit_code=proc.returncode or 0,
                logs=(stdout or b"").decode(errors="replace"),
                duration_seconds=time.time() - start,
            )
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


async def run_job(tenant_slug: str, spec: JobSpec) -> tuple[JobHandle, JobResult]:
    """Run a job for the given tenant. Tries K8s first, falls back to local."""
    namespace = namespace_for(tenant_slug)
    try:
        backend = _K8sBackend()
        loop = asyncio.get_running_loop()
        job_id = await loop.run_in_executor(None, backend.submit, namespace, spec)
        handle = JobHandle(job_id=job_id, namespace=namespace, backend="k8s")
        result = await backend.wait(namespace, job_id, spec.timeout_seconds + 60)
        return handle, result
    except Exception as exc:  # noqa: BLE001
        logger.info("k8s_runner_unavailable", error=str(exc))
        local = _LocalBackend()
        result = await local.run(spec)
        handle = JobHandle(
            job_id=f"local-{uuid.uuid4().hex[:10]}",
            namespace=namespace,
            backend="local",
        )
        return handle, result


async def stream_logs(
    handle: JobHandle, full_logs: str
) -> AsyncIterator[str]:
    """Stream logs line-by-line. Currently logs are returned in chunks once the
    job completes; this helper exists so the API surface is ready for a future
    follow-streaming implementation."""
    for line in (full_logs or "").splitlines():
        yield line
        await asyncio.sleep(0)

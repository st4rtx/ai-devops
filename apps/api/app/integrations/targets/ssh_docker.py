"""SSH + Docker connector.

Supports two flavours:
1. Direct SSH to a host that already has Docker installed; we run
   `docker compose` / `docker run` over SSH.
2. Local Docker socket (e.g. `unix:///var/run/docker.sock` or a TCP host) —
   used when DOCKER_SOCKET is set on the profile.

We deliberately depend on `paramiko` lazily — environments without it still
import this module fine; calls just degrade with a clear error.
"""
from __future__ import annotations

import asyncio
import io
import shlex
from dataclasses import dataclass
from typing import Iterable

import structlog

logger = structlog.get_logger()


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


@dataclass
class SSHTarget:
    host: str
    username: str
    port: int = 22
    private_key: str | None = None  # PEM content
    password: str | None = None
    docker_socket: str | None = None  # e.g. unix:///var/run/docker.sock or tcp://...

    @property
    def docker_env_prefix(self) -> str:
        return (
            f"DOCKER_HOST={shlex.quote(self.docker_socket)} "
            if self.docker_socket
            else ""
        )


def _connect(target: SSHTarget):
    """Open a paramiko SSHClient. Returns the client (caller must close)."""
    try:
        import paramiko  # type: ignore
    except Exception as exc:
        raise RuntimeError(
            "paramiko is not installed. Add `paramiko` to apps/api requirements."
        ) from exc

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    pkey = None
    if target.private_key:
        for cls in (paramiko.Ed25519Key, paramiko.RSAKey, paramiko.ECDSAKey):
            try:
                pkey = cls.from_private_key(io.StringIO(target.private_key))
                break
            except Exception:
                continue

    client.connect(
        hostname=target.host,
        port=target.port,
        username=target.username,
        pkey=pkey,
        password=target.password if pkey is None else None,
        timeout=15,
        banner_timeout=15,
        auth_timeout=15,
        allow_agent=False,
        look_for_keys=False,
    )
    return client


async def run_command(target: SSHTarget, command: str, timeout: int = 120) -> CommandResult:
    """Run a single shell command on the remote host."""

    def _exec() -> CommandResult:
        client = _connect(target)
        try:
            full = f"{target.docker_env_prefix}{command}"
            stdin, stdout, stderr = client.exec_command(full, timeout=timeout)
            stdin.close()
            out = stdout.read().decode("utf-8", "replace")
            err = stderr.read().decode("utf-8", "replace")
            code = stdout.channel.recv_exit_status()
            return CommandResult(exit_code=code, stdout=out, stderr=err)
        finally:
            client.close()

    return await asyncio.to_thread(_exec)


async def upload_text(target: SSHTarget, remote_path: str, content: str) -> None:
    """Write a small text file to the remote host via SFTP."""

    def _upload() -> None:
        client = _connect(target)
        try:
            sftp = client.open_sftp()
            try:
                # Ensure parent dir exists
                parent = remote_path.rsplit("/", 1)[0] or "/"
                if parent and parent != "/":
                    try:
                        sftp.stat(parent)
                    except IOError:
                        # mkdir -p via shell — sftp.mkdir is non-recursive
                        client.exec_command(f"mkdir -p {shlex.quote(parent)}")
                with sftp.open(remote_path, "w") as f:
                    f.write(content)
            finally:
                sftp.close()
        finally:
            client.close()

    await asyncio.to_thread(_upload)


async def health_check(target: SSHTarget) -> CommandResult:
    """Verify SSH + Docker are reachable. `docker version` exits 0 on success."""
    return await run_command(target, "docker version --format '{{.Server.Version}}'", timeout=15)


# ---- Higher-level operations ----


def _project_dir(slug: str, app_name: str) -> str:
    return f"/opt/ai-devops/{slug}/{app_name}"


async def deploy_compose(
    target: SSHTarget,
    *,
    tenant_slug: str,
    app_name: str,
    compose_yaml: str,
    env_lines: Iterable[str] = (),
) -> dict:
    """Deploy via docker compose: write files, then `compose up -d`.

    Returns a dict with `exit_code`, `logs`, `dir`.
    """
    safe_app = app_name.lower().replace("_", "-")
    safe_slug = tenant_slug.lower().replace("_", "-")
    project_dir = _project_dir(safe_slug, safe_app)

    await upload_text(target, f"{project_dir}/docker-compose.yml", compose_yaml)
    env_text = "\n".join(env_lines)
    if env_text:
        await upload_text(target, f"{project_dir}/.env", env_text)

    cmd = (
        f"cd {shlex.quote(project_dir)} && "
        f"docker compose pull && "
        f"docker compose up -d --remove-orphans && "
        f"docker compose ps"
    )
    res = await run_command(target, cmd, timeout=600)
    return {
        "exit_code": res.exit_code,
        "logs": res.combined,
        "dir": project_dir,
    }


async def fetch_logs(
    target: SSHTarget,
    *,
    tenant_slug: str,
    app_name: str,
    tail: int = 200,
) -> str:
    safe_app = app_name.lower().replace("_", "-")
    safe_slug = tenant_slug.lower().replace("_", "-")
    cmd = (
        f"cd {shlex.quote(_project_dir(safe_slug, safe_app))} && "
        f"docker compose logs --tail={int(tail)} --no-color"
    )
    res = await run_command(target, cmd, timeout=60)
    return res.combined


async def stop(
    target: SSHTarget, *, tenant_slug: str, app_name: str
) -> CommandResult:
    safe_app = app_name.lower().replace("_", "-")
    safe_slug = tenant_slug.lower().replace("_", "-")
    cmd = (
        f"cd {shlex.quote(_project_dir(safe_slug, safe_app))} && "
        f"docker compose down"
    )
    return await run_command(target, cmd, timeout=120)


def render_default_compose(
    *,
    image: str,
    app_name: str,
    container_port: int = 8080,
    host_port: int = 0,
) -> str:
    """A sensible default compose for a single web app."""
    safe_app = app_name.lower().replace("_", "-")
    port_line = (
        f'      - "{host_port}:{container_port}"\n' if host_port else ""
    )
    return f"""version: "3.8"
services:
  {safe_app}:
    image: {image}
    container_name: {safe_app}
    restart: unless-stopped
    ports:
{port_line}    env_file:
      - .env
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O- http://localhost:{container_port}/health || exit 0"]
      interval: 30s
      timeout: 5s
      retries: 3
"""

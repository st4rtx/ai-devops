"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

type Environment = {
  id: string;
  name: string;
  kind: string;
  namespace: string;
  requires_approval: boolean;
  config: Record<string, unknown>;
  server_profile_id: string | null;
  created_at: string;
};

type ServerProfile = {
  id: string;
  name: string;
  target_kind: string;
  host: string | null;
  last_health_status: string | null;
};

type Deployment = {
  id: string;
  environment_id: string;
  build_run_id: string | null;
  repository_id: string | null;
  image: string | null;
  git_ref: string | null;
  strategy: string;
  status: string;
  requested_by: string | null;
  approved_by: string | null;
  approved_at: string | null;
  notes: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
};

type DeploymentLogs = {
  id: string;
  status: string;
  logs: string | null;
  notes: string | null;
};

type BuildRun = {
  id: string;
  git_ref: string;
  status: string;
  language: string | null;
  repository_id: string;
};

const STATUS_STYLES: Record<string, string> = {
  pending: "bg-amber-100 text-amber-800",
  running: "bg-sky-100 text-sky-800",
  awaiting_approval: "bg-purple-100 text-purple-800",
  succeeded: "bg-emerald-100 text-emerald-800",
  failed: "bg-red-100 text-red-800",
  rejected: "bg-zinc-200 text-zinc-700",
};

const STRATEGIES = ["rolling", "blue_green", "canary"];
const KINDS = ["dev", "staging", "prod"];

export default function EnvironmentsPage() {
  const [envs, setEnvs] = useState<Environment[]>([]);
  const [deploys, setDeploys] = useState<Deployment[]>([]);
  const [builds, setBuilds] = useState<BuildRun[]>([]);
  const [logs, setLogs] = useState<DeploymentLogs | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Create-env form.
  const [envName, setEnvName] = useState("");
  const [envKind, setEnvKind] = useState("dev");
  const [requiresApproval, setRequiresApproval] = useState(false);
  const [envServerProfileId, setEnvServerProfileId] = useState("");
  const [servers, setServers] = useState<ServerProfile[]>([]);

  // Deploy form.
  const [depEnvId, setDepEnvId] = useState("");
  const [depBuildId, setDepBuildId] = useState("");
  const [depImage, setDepImage] = useState("");
  const [depRef, setDepRef] = useState("");
  const [depStrategy, setDepStrategy] = useState("rolling");
  const [depServerProfileId, setDepServerProfileId] = useState("");

  async function load() {
    try {
      setError(null);
      const [e, d, b, s] = await Promise.all([
        apiFetch<Environment[]>("/v1/environments"),
        apiFetch<Deployment[]>("/v1/deployments"),
        apiFetch<BuildRun[]>("/v1/builds").catch(() => [] as BuildRun[]),
        apiFetch<ServerProfile[]>("/v1/servers").catch(
          () => [] as ServerProfile[]
        ),
      ]);
      setEnvs(e);
      setDeploys(d);
      setBuilds(b);
      setServers(s);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    load();
    const id = setInterval(load, 5000);
    return () => clearInterval(id);
  }, []);

  async function createEnv(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/v1/environments", {
        method: "POST",
        body: JSON.stringify({
          name: envName,
          kind: envKind,
          requires_approval: requiresApproval || envKind === "prod",
          server_profile_id: envServerProfileId || null,
        }),
      });
      setEnvName("");
      setEnvKind("dev");
      setRequiresApproval(false);
      setEnvServerProfileId("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function createDeploy(e: React.FormEvent) {
    e.preventDefault();
    if (!depEnvId) return;
    try {
      await apiFetch("/v1/deployments", {
        method: "POST",
        body: JSON.stringify({
          environment_id: depEnvId,
          build_run_id: depBuildId || null,
          image: depImage || null,
          git_ref: depRef || null,
          strategy: depStrategy,
          server_profile_id: depServerProfileId || null,
        }),
      });
      setDepBuildId("");
      setDepImage("");
      setDepRef("");
      setDepStrategy("rolling");
      setDepServerProfileId("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function approve(id: string) {
    try {
      await apiFetch(`/v1/deployments/${id}/approve`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function reject(id: string) {
    if (!confirm("Reject this deployment?")) return;
    try {
      await apiFetch(`/v1/deployments/${id}/reject`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function showLogs(id: string) {
    try {
      const data = await apiFetch<DeploymentLogs>(`/v1/deployments/${id}`);
      setLogs(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-6 py-10 space-y-10">
      <div>
        <h1 className="text-2xl font-semibold">Environments & Deployments</h1>
        <p className="text-sm text-muted-foreground mt-1">
          DeployAgent ships a build to an environment using rolling, blue-green or canary.
          Production deploys pause for human approval.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <section className="grid gap-6 md:grid-cols-2">
        <form
          onSubmit={createEnv}
          className="rounded-lg border border-border bg-card p-4 space-y-3"
        >
          <h2 className="text-base font-semibold">New environment</h2>
          <div>
            <label className="block text-xs font-medium mb-1">Name</label>
            <input
              required
              value={envName}
              onChange={(e) => setEnvName(e.target.value)}
              placeholder="staging"
              className="w-full rounded-md border border-border px-3 py-2 text-sm"
            />
          </div>
          <div className="flex gap-3">
            <div className="flex-1">
              <label className="block text-xs font-medium mb-1">Kind</label>
              <select
                value={envKind}
                onChange={(e) => setEnvKind(e.target.value)}
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              >
                {KINDS.map((k) => (
                  <option key={k} value={k}>
                    {k}
                  </option>
                ))}
              </select>
            </div>
            <label className="flex items-end gap-2 text-xs">
              <input
                type="checkbox"
                checked={requiresApproval || envKind === "prod"}
                onChange={(e) => setRequiresApproval(e.target.checked)}
              />
              Requires approval
            </label>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">
              Target server (optional — defaults to in-cluster)
            </label>
            <select
              value={envServerProfileId}
              onChange={(e) => setEnvServerProfileId(e.target.value)}
              className="w-full rounded-md border border-border px-3 py-2 text-sm"
            >
              <option value="">— in-cluster (default) —</option>
              {servers.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} · {s.target_kind}
                  {s.last_health_status ? ` · ${s.last_health_status}` : ""}
                </option>
              ))}
            </select>
          </div>
          <button
            type="submit"
            className="rounded-md bg-foreground px-4 py-2 text-sm font-medium text-background"
          >
            Create environment
          </button>
        </form>

        <form
          onSubmit={createDeploy}
          className="rounded-lg border border-border bg-card p-4 space-y-3"
        >
          <h2 className="text-base font-semibold">Trigger deployment</h2>
          <div>
            <label className="block text-xs font-medium mb-1">Environment</label>
            <select
              required
              value={depEnvId}
              onChange={(e) => setDepEnvId(e.target.value)}
              className="w-full rounded-md border border-border px-3 py-2 text-sm"
            >
              <option value="">Select…</option>
              {envs.map((env) => (
                <option key={env.id} value={env.id}>
                  {env.name} ({env.kind})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">
              Build (optional — picks succeeded build)
            </label>
            <select
              value={depBuildId}
              onChange={(e) => setDepBuildId(e.target.value)}
              className="w-full rounded-md border border-border px-3 py-2 text-sm"
            >
              <option value="">— direct image / ref —</option>
              {builds
                .filter((b) => b.status === "succeeded")
                .map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.git_ref} · {b.language || "?"} · {b.id.slice(0, 8)}
                  </option>
                ))}
            </select>
          </div>
          <div className="flex gap-3">
            <div className="flex-1">
              <label className="block text-xs font-medium mb-1">Image</label>
              <input
                value={depImage}
                onChange={(e) => setDepImage(e.target.value)}
                placeholder="ghcr.io/org/app:tag"
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Strategy</label>
              <select
                value={depStrategy}
                onChange={(e) => setDepStrategy(e.target.value)}
                className="rounded-md border border-border px-3 py-2 text-sm"
              >
                {STRATEGIES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">
              Override target server (optional)
            </label>
            <select
              value={depServerProfileId}
              onChange={(e) => setDepServerProfileId(e.target.value)}
              className="w-full rounded-md border border-border px-3 py-2 text-sm"
            >
              <option value="">— use environment default —</option>
              {servers.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} · {s.target_kind}
                </option>
              ))}
            </select>
          </div>
          <button
            type="submit"
            className="rounded-md bg-foreground px-4 py-2 text-sm font-medium text-background"
          >
            Deploy
          </button>
        </form>
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-3">Environments ({envs.length})</h2>
        <div className="grid gap-3 md:grid-cols-3">
          {envs.map((env) => (
            <div
              key={env.id}
              className="rounded-lg border border-border bg-card p-4 text-sm"
            >
              <div className="flex items-center justify-between mb-1">
                <div className="font-semibold">{env.name}</div>
                <span className="text-xs uppercase text-muted-foreground">
                  {env.kind}
                </span>
              </div>
              <div className="text-xs font-mono text-muted-foreground break-all">
                ns: {env.namespace}
              </div>
              {env.server_profile_id && (
                <div className="mt-1 text-xs text-muted-foreground">
                  target:{" "}
                  <span className="font-mono">
                    {servers.find((s) => s.id === env.server_profile_id)?.name ||
                      env.server_profile_id.slice(0, 8)}
                  </span>
                </div>
              )}
              {env.requires_approval && (
                <div className="mt-2 inline-block rounded bg-purple-100 px-2 py-0.5 text-xs text-purple-800">
                  approval required
                </div>
              )}
            </div>
          ))}
          {envs.length === 0 && (
            <div className="text-sm text-muted-foreground">
              No environments yet — create one above.
            </div>
          )}
        </div>
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-3">Deployments timeline</h2>
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <table className="w-full text-sm">
            <thead className="border-b border-border bg-muted/30 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-2 text-left">Status</th>
                <th className="px-4 py-2 text-left">Env</th>
                <th className="px-4 py-2 text-left">Strategy</th>
                <th className="px-4 py-2 text-left">Image / Ref</th>
                <th className="px-4 py-2 text-left">Created</th>
                <th className="px-4 py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {deploys.map((d) => {
                const env = envs.find((e) => e.id === d.environment_id);
                return (
                  <tr key={d.id} className="border-b border-border last:border-0">
                    <td className="px-4 py-2">
                      <span
                        className={`rounded px-2 py-0.5 text-xs ${
                          STATUS_STYLES[d.status] || "bg-muted text-foreground"
                        }`}
                      >
                        {d.status}
                      </span>
                    </td>
                    <td className="px-4 py-2">{env?.name || "—"}</td>
                    <td className="px-4 py-2 font-mono text-xs">{d.strategy}</td>
                    <td className="px-4 py-2 text-xs">
                      {d.image || d.git_ref || "—"}
                    </td>
                    <td className="px-4 py-2 text-xs text-muted-foreground">
                      {new Date(d.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-2 text-right space-x-2">
                      <button
                        onClick={() => showLogs(d.id)}
                        className="text-sm underline"
                      >
                        Logs
                      </button>
                      {d.status === "awaiting_approval" && (
                        <>
                          <button
                            onClick={() => approve(d.id)}
                            className="rounded bg-emerald-600 px-2 py-1 text-xs font-medium text-white"
                          >
                            Approve
                          </button>
                          <button
                            onClick={() => reject(d.id)}
                            className="rounded bg-red-600 px-2 py-1 text-xs font-medium text-white"
                          >
                            Reject
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                );
              })}
              {deploys.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-muted-foreground">
                    No deployments yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {logs && (
        <section className="rounded-lg border border-border bg-card p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-base font-semibold">
              Deployment logs · status:{" "}
              <span className="font-mono text-sm">{logs.status}</span>
            </h3>
            <button
              onClick={() => setLogs(null)}
              className="text-xs text-muted-foreground hover:underline"
            >
              Close
            </button>
          </div>
          {logs.notes && (
            <p className="text-sm text-muted-foreground mb-2">{logs.notes}</p>
          )}
          <pre className="max-h-[400px] overflow-auto whitespace-pre-wrap rounded bg-black/95 p-3 text-xs text-emerald-200">
            {logs.logs || "—"}
          </pre>
        </section>
      )}
    </div>
  );
}

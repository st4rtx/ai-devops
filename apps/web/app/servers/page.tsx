"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

type ServerProfile = {
  id: string;
  name: string;
  target_kind: "docker" | "kubeconfig" | string;
  description: string | null;
  host: string | null;
  port: number | null;
  username: string | null;
  docker_socket: string | null;
  k8s_namespace: string | null;
  k8s_context: string | null;
  has_private_key: boolean;
  has_password: boolean;
  has_kubeconfig: boolean;
  last_health_status: string | null;
  last_health_message: string | null;
  last_health_at: string | null;
  extras: Record<string, unknown>;
  created_at: string;
};

const HEALTH_STYLES: Record<string, string> = {
  ok: "bg-emerald-100 text-emerald-800",
  failed: "bg-red-100 text-red-800",
};

type Mode = "docker" | "kubeconfig" | null;

export default function ServersPage() {
  const [servers, setServers] = useState<ServerProfile[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [mode, setMode] = useState<Mode>(null);

  // Docker form
  const [dName, setDName] = useState("");
  const [dDescription, setDDescription] = useState("");
  const [dHost, setDHost] = useState("");
  const [dPort, setDPort] = useState(22);
  const [dUsername, setDUsername] = useState("root");
  const [dKey, setDKey] = useState("");
  const [dPassword, setDPassword] = useState("");
  const [dSocket, setDSocket] = useState("");

  // K8s form
  const [kName, setKName] = useState("");
  const [kDescription, setKDescription] = useState("");
  const [kKubeconfig, setKKubeconfig] = useState("");
  const [kNamespace, setKNamespace] = useState("default");
  const [kContext, setKContext] = useState("");

  async function load() {
    try {
      setError(null);
      const data = await apiFetch<ServerProfile[]>("/v1/servers");
      setServers(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    load();
    const id = setInterval(load, 8000);
    return () => clearInterval(id);
  }, []);

  function resetForms() {
    setDName("");
    setDDescription("");
    setDHost("");
    setDPort(22);
    setDUsername("root");
    setDKey("");
    setDPassword("");
    setDSocket("");
    setKName("");
    setKDescription("");
    setKKubeconfig("");
    setKNamespace("default");
    setKContext("");
    setMode(null);
  }

  async function createDocker(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/v1/servers", {
        method: "POST",
        body: JSON.stringify({
          name: dName,
          target_kind: "docker",
          description: dDescription || null,
          host: dHost,
          port: Number(dPort) || 22,
          username: dUsername,
          private_key: dKey || null,
          password: dPassword || null,
          docker_socket: dSocket || null,
        }),
      });
      resetForms();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function createK8s(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/v1/servers", {
        method: "POST",
        body: JSON.stringify({
          name: kName,
          target_kind: "kubeconfig",
          description: kDescription || null,
          kubeconfig: kKubeconfig,
          k8s_namespace: kNamespace || "default",
          k8s_context: kContext || null,
        }),
      });
      resetForms();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function testServer(id: string) {
    setBusy(id);
    try {
      await apiFetch(`/v1/servers/${id}/test`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  }

  async function removeServer(id: string) {
    if (!confirm("Delete this server profile?")) return;
    try {
      await apiFetch(`/v1/servers/${id}`, { method: "DELETE" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-6 py-10 space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Target Servers</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Bring your own Docker host (via SSH) or external Kubernetes cluster
          (via kubeconfig). DeployAgent uses these to roll out builds outside
          the platform cluster.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <section className="flex flex-wrap gap-3">
        <button
          onClick={() => setMode(mode === "docker" ? null : "docker")}
          className="rounded-md border border-border bg-card px-4 py-2 text-sm font-medium hover:bg-muted/40"
        >
          + Add Docker server
        </button>
        <button
          onClick={() => setMode(mode === "kubeconfig" ? null : "kubeconfig")}
          className="rounded-md border border-border bg-card px-4 py-2 text-sm font-medium hover:bg-muted/40"
        >
          + Add Kubernetes cluster
        </button>
      </section>

      {mode === "docker" && (
        <form
          onSubmit={createDocker}
          className="rounded-lg border border-border bg-card p-4 space-y-3"
        >
          <h2 className="text-base font-semibold">New Docker server (SSH)</h2>
          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <label className="block text-xs font-medium mb-1">Name</label>
              <input
                required
                value={dName}
                onChange={(e) => setDName(e.target.value)}
                placeholder="prod-docker-1"
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Description</label>
              <input
                value={dDescription}
                onChange={(e) => setDDescription(e.target.value)}
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Host</label>
              <input
                required
                value={dHost}
                onChange={(e) => setDHost(e.target.value)}
                placeholder="1.2.3.4 or example.com"
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              />
            </div>
            <div className="flex gap-3">
              <div className="w-24">
                <label className="block text-xs font-medium mb-1">Port</label>
                <input
                  type="number"
                  value={dPort}
                  onChange={(e) => setDPort(Number(e.target.value))}
                  className="w-full rounded-md border border-border px-3 py-2 text-sm"
                />
              </div>
              <div className="flex-1">
                <label className="block text-xs font-medium mb-1">User</label>
                <input
                  required
                  value={dUsername}
                  onChange={(e) => setDUsername(e.target.value)}
                  className="w-full rounded-md border border-border px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div className="md:col-span-2">
              <label className="block text-xs font-medium mb-1">
                Private key (PEM) — optional if password set
              </label>
              <textarea
                value={dKey}
                onChange={(e) => setDKey(e.target.value)}
                rows={5}
                placeholder="-----BEGIN OPENSSH PRIVATE KEY-----"
                className="w-full rounded-md border border-border px-3 py-2 text-xs font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">
                Password (alt. to key)
              </label>
              <input
                type="password"
                value={dPassword}
                onChange={(e) => setDPassword(e.target.value)}
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">
                Docker socket (optional)
              </label>
              <input
                value={dSocket}
                onChange={(e) => setDSocket(e.target.value)}
                placeholder="/var/run/docker.sock"
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="flex gap-2">
            <button
              type="submit"
              className="rounded-md bg-foreground px-4 py-2 text-sm font-medium text-background"
            >
              Save Docker server
            </button>
            <button
              type="button"
              onClick={resetForms}
              className="rounded-md border border-border px-4 py-2 text-sm"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {mode === "kubeconfig" && (
        <form
          onSubmit={createK8s}
          className="rounded-lg border border-border bg-card p-4 space-y-3"
        >
          <h2 className="text-base font-semibold">New Kubernetes cluster (kubeconfig)</h2>
          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <label className="block text-xs font-medium mb-1">Name</label>
              <input
                required
                value={kName}
                onChange={(e) => setKName(e.target.value)}
                placeholder="prod-eks"
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Description</label>
              <input
                value={kDescription}
                onChange={(e) => setKDescription(e.target.value)}
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Namespace</label>
              <input
                value={kNamespace}
                onChange={(e) => setKNamespace(e.target.value)}
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Context (optional)</label>
              <input
                value={kContext}
                onChange={(e) => setKContext(e.target.value)}
                className="w-full rounded-md border border-border px-3 py-2 text-sm"
              />
            </div>
            <div className="md:col-span-2">
              <label className="block text-xs font-medium mb-1">
                kubeconfig YAML
              </label>
              <textarea
                required
                value={kKubeconfig}
                onChange={(e) => setKKubeconfig(e.target.value)}
                rows={10}
                placeholder="apiVersion: v1&#10;kind: Config&#10;clusters: ..."
                className="w-full rounded-md border border-border px-3 py-2 text-xs font-mono"
              />
            </div>
          </div>
          <div className="flex gap-2">
            <button
              type="submit"
              className="rounded-md bg-foreground px-4 py-2 text-sm font-medium text-background"
            >
              Save Kubernetes cluster
            </button>
            <button
              type="button"
              onClick={resetForms}
              className="rounded-md border border-border px-4 py-2 text-sm"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      <section>
        <h2 className="text-lg font-semibold mb-3">
          Servers ({servers.length})
        </h2>
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <table className="w-full text-sm">
            <thead className="border-b border-border bg-muted/30 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-2 text-left">Name</th>
                <th className="px-4 py-2 text-left">Kind</th>
                <th className="px-4 py-2 text-left">Endpoint</th>
                <th className="px-4 py-2 text-left">Health</th>
                <th className="px-4 py-2 text-left">Last check</th>
                <th className="px-4 py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {servers.map((s) => (
                <tr key={s.id} className="border-b border-border last:border-0">
                  <td className="px-4 py-2">
                    <div className="font-medium">{s.name}</div>
                    {s.description && (
                      <div className="text-xs text-muted-foreground">
                        {s.description}
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-2 font-mono text-xs">{s.target_kind}</td>
                  <td className="px-4 py-2 text-xs">
                    {s.target_kind === "docker"
                      ? `${s.username || "?"}@${s.host || "?"}:${s.port || 22}`
                      : `ns=${s.k8s_namespace || "default"}${
                          s.k8s_context ? ` · ctx=${s.k8s_context}` : ""
                        }`}
                  </td>
                  <td className="px-4 py-2">
                    <span
                      className={`rounded px-2 py-0.5 text-xs ${
                        HEALTH_STYLES[s.last_health_status || ""] ||
                        "bg-muted text-foreground"
                      }`}
                    >
                      {s.last_health_status || "unknown"}
                    </span>
                    {s.last_health_message && (
                      <div className="mt-1 text-xs text-muted-foreground line-clamp-2">
                        {s.last_health_message}
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-2 text-xs text-muted-foreground">
                    {s.last_health_at
                      ? new Date(s.last_health_at).toLocaleString()
                      : "—"}
                  </td>
                  <td className="px-4 py-2 text-right space-x-2">
                    <button
                      onClick={() => testServer(s.id)}
                      disabled={busy === s.id}
                      className="rounded bg-sky-600 px-2 py-1 text-xs font-medium text-white disabled:opacity-60"
                    >
                      {busy === s.id ? "Testing…" : "Test"}
                    </button>
                    <button
                      onClick={() => removeServer(s.id)}
                      className="rounded bg-red-600 px-2 py-1 text-xs font-medium text-white"
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
              {servers.length === 0 && (
                <tr>
                  <td
                    colSpan={6}
                    className="px-4 py-6 text-center text-muted-foreground"
                  >
                    No servers yet — add a Docker host or Kubernetes cluster
                    above.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

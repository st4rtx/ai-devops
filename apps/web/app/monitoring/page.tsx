"use client";

import { useEffect, useState } from "react";

import Sparkline from "@/components/Sparkline";
import { apiFetch } from "@/lib/api";

type Series = {
  name: string;
  labels: Record<string, string>;
  samples: [number, number][];
};

type LiveAlert = {
  labels: Record<string, string>;
  annotations: Record<string, string>;
  state: string;
  value?: string;
};

type LogEntry = {
  timestamp: number;
  level: string;
  message: string;
  labels: Record<string, string>;
};

type Runbook = {
  id: string;
  name: string;
  description: string | null;
  match: Record<string, string>;
  steps: { name: string; command: string }[];
  auto_run: boolean;
  created_at: string;
};

const DEFAULT_QUERIES: { label: string; query: string; color: string }[] = [
  { label: "Request rate", query: "rate(http_requests_total[5m])", color: "#0ea5e9" },
  {
    label: "5xx error rate",
    query: "rate(http_requests_total{status=~'5..'}[5m])",
    color: "#ef4444",
  },
  { label: "Pod CPU (cores)", query: "sum(rate(container_cpu_usage_seconds_total[5m]))", color: "#22c55e" },
  { label: "Memory (Mi)", query: "sum(container_memory_working_set_bytes) / 1048576", color: "#a855f7" },
];

export default function MonitoringPage() {
  const [series, setSeries] = useState<Record<string, Series[]>>({});
  const [liveAlerts, setLiveAlerts] = useState<LiveAlert[]>([]);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [logQuery, setLogQuery] = useState("");
  const [runbooks, setRunbooks] = useState<Runbook[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Runbook form
  const [rbName, setRbName] = useState("");
  const [rbDesc, setRbDesc] = useState("");
  const [rbMatchKey, setRbMatchKey] = useState("alertname");
  const [rbMatchVal, setRbMatchVal] = useState("");
  const [rbStepName, setRbStepName] = useState("restart-app");
  const [rbStepCmd, setRbStepCmd] = useState(
    "echo 'kubectl rollout restart deployment/app'",
  );
  const [rbAutoRun, setRbAutoRun] = useState(false);

  async function loadAll() {
    try {
      setError(null);
      const next: Record<string, Series[]> = {};
      await Promise.all(
        DEFAULT_QUERIES.map(async (q) => {
          const r = await apiFetch<Series[]>(
            `/v1/metrics?query=${encodeURIComponent(q.query)}&minutes=60`,
          );
          next[q.label] = r;
        }),
      );
      setSeries(next);
      setLiveAlerts(await apiFetch<LiveAlert[]>("/v1/metrics/live-alerts"));
      setLogs(
        await apiFetch<LogEntry[]>(
          `/v1/logs?query=${encodeURIComponent(logQuery)}&minutes=30&limit=120`,
        ),
      );
      setRunbooks(await apiFetch<Runbook[]>("/v1/runbooks"));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    loadAll();
    const id = setInterval(loadAll, 15000);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [logQuery]);

  async function searchLogs(e: React.FormEvent) {
    e.preventDefault();
    await loadAll();
  }

  async function ingestDemoAlert() {
    try {
      await apiFetch("/v1/alerts/ingest", {
        method: "POST",
        body: JSON.stringify({
          alerts: [
            {
              labels: {
                alertname: "HighErrorRate",
                severity: "warning",
                service: "app",
                namespace: "demo",
              },
              annotations: {
                summary: "Error rate above 1%",
                description: "5xx ratio has been > 1% for 5 minutes.",
              },
              status: "firing",
              startsAt: new Date().toISOString(),
            },
          ],
        }),
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function createRunbook(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/v1/runbooks", {
        method: "POST",
        body: JSON.stringify({
          name: rbName,
          description: rbDesc || null,
          match: rbMatchKey && rbMatchVal ? { [rbMatchKey]: rbMatchVal } : {},
          steps: [{ name: rbStepName, command: rbStepCmd }],
          auto_run: rbAutoRun,
        }),
      });
      setRbName("");
      setRbDesc("");
      setRbMatchVal("");
      setRbStepName("restart-app");
      setRbStepCmd("echo 'kubectl rollout restart deployment/app'");
      setRbAutoRun(false);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function deleteRunbook(id: string) {
    if (!confirm("Delete this runbook?")) return;
    try {
      await apiFetch(`/v1/runbooks/${id}`, { method: "DELETE" });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const SEV: Record<string, string> = {
    critical: "bg-red-100 text-red-800",
    warning: "bg-amber-100 text-amber-800",
    info: "bg-sky-100 text-sky-800",
  };
  const LEVEL: Record<string, string> = {
    error: "text-red-300",
    warn: "text-amber-300",
    info: "text-emerald-200",
  };

  return (
    <div className="mx-auto max-w-6xl px-6 py-10 space-y-10">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Monitoring</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Live tenant metrics, log search, and runbook management.
          </p>
        </div>
        <button
          onClick={ingestDemoAlert}
          className="rounded-md border border-border px-3 py-2 text-sm hover:bg-muted"
        >
          Push demo alert
        </button>
      </div>

      {error && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <section>
        <h2 className="text-lg font-semibold mb-3">Metrics (last 60 min)</h2>
        <div className="grid gap-4 md:grid-cols-2">
          {DEFAULT_QUERIES.map((q) => {
            const s = (series[q.label] || [])[0];
            const points: [number, number][] = (s?.samples || []) as [number, number][];
            return (
              <div
                key={q.label}
                className="rounded-lg border border-border bg-card p-4"
              >
                <div className="text-sm font-semibold">{q.label}</div>
                <div className="text-xs font-mono text-muted-foreground mb-2">
                  {q.query}
                </div>
                <Sparkline points={points} width={520} height={70} stroke={q.color} />
              </div>
            );
          })}
        </div>
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-3">
          Live alerts ({liveAlerts.length})
        </h2>
        <div className="rounded-lg border border-border bg-card overflow-hidden">
          <table className="w-full text-sm">
            <thead className="border-b border-border bg-muted/30 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-2 text-left">Severity</th>
                <th className="px-4 py-2 text-left">Name</th>
                <th className="px-4 py-2 text-left">Service</th>
                <th className="px-4 py-2 text-left">Summary</th>
              </tr>
            </thead>
            <tbody>
              {liveAlerts.map((a, i) => (
                <tr key={i} className="border-b border-border last:border-0">
                  <td className="px-4 py-2">
                    <span
                      className={`rounded px-2 py-0.5 text-xs ${
                        SEV[a.labels.severity] || "bg-muted"
                      }`}
                    >
                      {a.labels.severity}
                    </span>
                  </td>
                  <td className="px-4 py-2 font-mono text-xs">
                    {a.labels.alertname}
                  </td>
                  <td className="px-4 py-2 text-xs">{a.labels.service || "—"}</td>
                  <td className="px-4 py-2 text-muted-foreground">
                    {a.annotations.summary}
                  </td>
                </tr>
              ))}
              {liveAlerts.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-6 text-center text-muted-foreground">
                    No firing alerts.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-3">Log search</h2>
        <form onSubmit={searchLogs} className="flex gap-2 mb-3">
          <input
            value={logQuery}
            onChange={(e) => setLogQuery(e.target.value)}
            placeholder='e.g. "error" or "panic"'
            className="flex-1 rounded-md border border-border px-3 py-2 text-sm"
          />
          <button
            type="submit"
            className="rounded-md bg-foreground px-4 py-2 text-sm font-medium text-background"
          >
            Search
          </button>
        </form>
        <div className="rounded-lg bg-black/95 p-3 max-h-[360px] overflow-auto text-xs font-mono">
          {logs.map((l, i) => (
            <div key={i} className={LEVEL[l.level] || "text-zinc-300"}>
              <span className="text-zinc-500">
                {new Date(l.timestamp * 1000).toLocaleTimeString()}{" "}
              </span>
              <span className="uppercase mr-2">[{l.level}]</span>
              {l.message}
            </div>
          ))}
          {logs.length === 0 && <div className="text-zinc-500">no logs</div>}
        </div>
      </section>

      <section>
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-lg font-semibold">
            Runbooks ({runbooks.length})
          </h2>
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          <form
            onSubmit={createRunbook}
            className="rounded-lg border border-border bg-card p-4 space-y-3 text-sm"
          >
            <h3 className="font-semibold">New runbook</h3>
            <input
              required
              value={rbName}
              onChange={(e) => setRbName(e.target.value)}
              placeholder="restart-app"
              className="w-full rounded-md border border-border px-3 py-2"
            />
            <input
              value={rbDesc}
              onChange={(e) => setRbDesc(e.target.value)}
              placeholder="Description"
              className="w-full rounded-md border border-border px-3 py-2"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                value={rbMatchKey}
                onChange={(e) => setRbMatchKey(e.target.value)}
                placeholder="match key (alertname)"
                className="rounded-md border border-border px-3 py-2"
              />
              <input
                value={rbMatchVal}
                onChange={(e) => setRbMatchVal(e.target.value)}
                placeholder="match regex (HighErrorRate)"
                className="rounded-md border border-border px-3 py-2"
              />
            </div>
            <input
              value={rbStepName}
              onChange={(e) => setRbStepName(e.target.value)}
              placeholder="step name"
              className="w-full rounded-md border border-border px-3 py-2"
            />
            <textarea
              value={rbStepCmd}
              onChange={(e) => setRbStepCmd(e.target.value)}
              placeholder="shell command"
              rows={3}
              className="w-full rounded-md border border-border px-3 py-2 font-mono"
            />
            <label className="flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={rbAutoRun}
                onChange={(e) => setRbAutoRun(e.target.checked)}
              />
              Auto-run on matching alert
            </label>
            <button
              type="submit"
              className="rounded-md bg-foreground px-4 py-2 text-sm font-medium text-background"
            >
              Save runbook
            </button>
          </form>

          <div className="space-y-3">
            {runbooks.map((rb) => (
              <div
                key={rb.id}
                className="rounded-lg border border-border bg-card p-4 text-sm"
              >
                <div className="flex items-center justify-between">
                  <div className="font-semibold">{rb.name}</div>
                  <div className="flex items-center gap-2">
                    {rb.auto_run && (
                      <span className="rounded bg-emerald-100 px-2 py-0.5 text-xs text-emerald-800">
                        auto
                      </span>
                    )}
                    <button
                      onClick={() => deleteRunbook(rb.id)}
                      className="text-xs text-red-600 hover:underline"
                    >
                      Delete
                    </button>
                  </div>
                </div>
                {rb.description && (
                  <p className="text-xs text-muted-foreground mt-1">
                    {rb.description}
                  </p>
                )}
                <div className="mt-2 text-xs">
                  <span className="font-medium">Match:</span>{" "}
                  <span className="font-mono text-muted-foreground">
                    {Object.entries(rb.match || {})
                      .map(([k, v]) => `${k}=${v}`)
                      .join(", ") || "—"}
                  </span>
                </div>
                <ol className="mt-2 list-decimal list-inside text-xs space-y-1">
                  {(rb.steps || []).map((s, i) => (
                    <li key={i}>
                      <span className="font-medium">{s.name}:</span>{" "}
                      <span className="font-mono text-muted-foreground">
                        {s.command}
                      </span>
                    </li>
                  ))}
                </ol>
              </div>
            ))}
            {runbooks.length === 0 && (
              <div className="text-sm text-muted-foreground">
                No runbooks yet.
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}

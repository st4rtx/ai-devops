"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

type Incident = {
  id: string;
  title: string;
  severity: string;
  status: string;
  summary: string | null;
  runbook_id: string | null;
  runbook_status: string | null;
  timeline: { at: string; kind: string; message: string }[];
  github_issue_url: string | null;
  acknowledged_at: string | null;
  resolved_at: string | null;
  created_at: string;
};

type IncidentDetail = Incident & { runbook_logs: string | null };

const STATUS_STYLES: Record<string, string> = {
  open: "bg-red-100 text-red-800",
  acknowledged: "bg-amber-100 text-amber-800",
  resolved: "bg-emerald-100 text-emerald-800",
};

const RUNBOOK_STYLES: Record<string, string> = {
  running: "bg-sky-100 text-sky-800",
  succeeded: "bg-emerald-100 text-emerald-800",
  failed: "bg-red-100 text-red-800",
  skipped: "bg-muted text-foreground",
};

const SEVERITY_STYLES: Record<string, string> = {
  critical: "bg-red-100 text-red-800",
  warning: "bg-amber-100 text-amber-800",
  info: "bg-sky-100 text-sky-800",
};

export default function IncidentsPage() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [selected, setSelected] = useState<IncidentDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setError(null);
      const data = await apiFetch<Incident[]>("/v1/incidents");
      setIncidents(data);
      if (selected) {
        try {
          const fresh = await apiFetch<IncidentDetail>(
            `/v1/incidents/${selected.id}`,
          );
          setSelected(fresh);
        } catch {}
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function openDetail(id: string) {
    try {
      const data = await apiFetch<IncidentDetail>(`/v1/incidents/${id}`);
      setSelected(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function action(path: string) {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch(`/v1/incidents/${selected.id}/${path}`, {
        method: "POST",
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const filtered =
    statusFilter === "all"
      ? incidents
      : incidents.filter((i) => i.status === statusFilter);

  return (
    <div className="mx-auto max-w-6xl px-6 py-10 space-y-8">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Incidents</h1>
          <p className="text-sm text-muted-foreground mt-1">
            IncidentAgent triages alerts, runs runbooks, and tracks resolution.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="text-xs text-muted-foreground">Status</label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-md border border-border px-3 py-2 text-sm"
          >
            <option value="all">All</option>
            <option value="open">Open</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="resolved">Resolved</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <section>
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <table className="w-full text-sm">
            <thead className="border-b border-border bg-muted/30 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-2 text-left">Status</th>
                <th className="px-4 py-2 text-left">Severity</th>
                <th className="px-4 py-2 text-left">Title</th>
                <th className="px-4 py-2 text-left">Runbook</th>
                <th className="px-4 py-2 text-left">Created</th>
                <th className="px-4 py-2"></th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((i) => (
                <tr key={i.id} className="border-b border-border last:border-0">
                  <td className="px-4 py-2">
                    <span
                      className={`rounded px-2 py-0.5 text-xs ${
                        STATUS_STYLES[i.status] || "bg-muted text-foreground"
                      }`}
                    >
                      {i.status}
                    </span>
                  </td>
                  <td className="px-4 py-2">
                    <span
                      className={`rounded px-2 py-0.5 text-xs ${
                        SEVERITY_STYLES[i.severity] ||
                        "bg-muted text-foreground"
                      }`}
                    >
                      {i.severity}
                    </span>
                  </td>
                  <td className="px-4 py-2 font-medium">{i.title}</td>
                  <td className="px-4 py-2">
                    {i.runbook_status ? (
                      <span
                        className={`rounded px-2 py-0.5 text-xs ${
                          RUNBOOK_STYLES[i.runbook_status] ||
                          "bg-muted text-foreground"
                        }`}
                      >
                        {i.runbook_status}
                      </span>
                    ) : i.runbook_id ? (
                      <span className="text-xs text-muted-foreground">
                        attached
                      </span>
                    ) : (
                      <span className="text-xs text-muted-foreground">—</span>
                    )}
                  </td>
                  <td className="px-4 py-2 text-muted-foreground text-xs">
                    {new Date(i.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-2 text-right">
                    <button
                      onClick={() => openDetail(i.id)}
                      className="text-sm text-foreground underline"
                    >
                      Detail
                    </button>
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td
                    colSpan={6}
                    className="px-4 py-6 text-center text-muted-foreground"
                  >
                    No incidents — push a demo alert from the Monitoring page.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {selected && (
        <section className="rounded-lg border border-border bg-card p-5 space-y-4">
          <div className="flex items-start justify-between">
            <div>
              <h2 className="text-lg font-semibold">{selected.title}</h2>
              <div className="flex flex-wrap items-center gap-2 mt-2">
                <span
                  className={`rounded px-2 py-0.5 text-xs ${
                    STATUS_STYLES[selected.status] || "bg-muted"
                  }`}
                >
                  {selected.status}
                </span>
                <span
                  className={`rounded px-2 py-0.5 text-xs ${
                    SEVERITY_STYLES[selected.severity] || "bg-muted"
                  }`}
                >
                  {selected.severity}
                </span>
                {selected.runbook_status && (
                  <span
                    className={`rounded px-2 py-0.5 text-xs ${
                      RUNBOOK_STYLES[selected.runbook_status] || "bg-muted"
                    }`}
                  >
                    runbook: {selected.runbook_status}
                  </span>
                )}
                {selected.github_issue_url && (
                  <a
                    href={selected.github_issue_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-xs underline text-foreground"
                  >
                    GitHub issue
                  </a>
                )}
              </div>
              {selected.summary && (
                <p className="text-sm text-muted-foreground mt-2 max-w-2xl">
                  {selected.summary}
                </p>
              )}
            </div>
            <button
              onClick={() => setSelected(null)}
              className="text-xs text-muted-foreground hover:underline"
            >
              Close
            </button>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => action("ack")}
              disabled={busy || selected.status !== "open"}
              className="rounded-md border border-border px-3 py-1.5 text-sm disabled:opacity-50"
            >
              Acknowledge
            </button>
            <button
              onClick={() => action("resolve")}
              disabled={busy || selected.status === "resolved"}
              className="rounded-md border border-border px-3 py-1.5 text-sm disabled:opacity-50"
            >
              Resolve
            </button>
            <button
              onClick={() => action("run-runbook")}
              disabled={
                busy ||
                !selected.runbook_id ||
                selected.runbook_status === "running"
              }
              className="rounded-md bg-foreground px-3 py-1.5 text-sm text-background disabled:opacity-50"
            >
              {selected.runbook_status === "running"
                ? "Runbook running..."
                : "Run runbook"}
            </button>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div>
              <h3 className="text-xs font-semibold uppercase mb-2">
                Timeline
              </h3>
              <ol className="space-y-2 max-h-[400px] overflow-auto rounded border border-border p-3 text-sm">
                {(selected.timeline || []).map((evt, idx) => (
                  <li key={idx} className="flex gap-3">
                    <span className="text-xs text-muted-foreground w-32 shrink-0 font-mono">
                      {new Date(evt.at).toLocaleString()}
                    </span>
                    <span className="text-xs uppercase font-semibold w-20 shrink-0">
                      {evt.kind}
                    </span>
                    <span className="text-foreground">{evt.message}</span>
                  </li>
                ))}
                {(!selected.timeline || selected.timeline.length === 0) && (
                  <li className="text-muted-foreground text-sm">
                    No events yet.
                  </li>
                )}
              </ol>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase mb-2">
                Runbook logs
              </h3>
              <pre className="max-h-[400px] overflow-auto whitespace-pre-wrap rounded bg-black/95 p-3 text-xs text-emerald-200">
                {selected.runbook_logs || "—"}
              </pre>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}

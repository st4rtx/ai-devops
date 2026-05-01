"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

const STAGES = [
  { key: "planner", label: "Plan" },
  { key: "coder", label: "Code" },
  { key: "build_test", label: "Build & Test" },
  { key: "release", label: "Release" },
  { key: "deploy", label: "Deploy" },
  { key: "operate", label: "Operate" },
  { key: "monitor", label: "Monitor" },
  { key: "feedback", label: "Feedback" },
];

type Me = {
  user_id: string;
  email: string;
  full_name: string | null;
  tenant_slug: string | null;
};

type AgentRun = {
  id: string;
  agent_type: string;
  status: string;
  created_at: string;
};

export default function DashboardPage() {
  const [me, setMe] = useState<Me | null>(null);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      const [meData, runsData] = await Promise.all([
        apiFetch<Me>("/v1/auth/me"),
        apiFetch<AgentRun[]>("/v1/agents/runs"),
      ]);
      setMe(meData);
      setRuns(runsData);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function trigger(agent: string) {
    try {
      await apiFetch("/v1/agents/runs", {
        method: "POST",
        body: JSON.stringify({
          agent_type: agent,
          input_payload: { feature: "Sample run from dashboard" },
        }),
      });
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <main className="mx-auto max-w-6xl px-6 py-10">
      <header className="mb-8 flex items-end justify-between">
        <div>
          <p className="text-xs uppercase tracking-wider text-muted-foreground">
            Workspace
          </p>
          <h1 className="text-3xl font-semibold">
            {me?.tenant_slug ?? "Loading..."}
          </h1>
          <p className="text-sm text-muted-foreground">{me?.email}</p>
        </div>
      </header>

      {error && (
        <p className="mb-4 rounded border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">
          {error}
        </p>
      )}

      <section className="mb-10">
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wider text-muted-foreground">
          DevOps Lifecycle
        </h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {STAGES.map((s) => (
            <button
              key={s.key}
              onClick={() => trigger(s.key)}
              className="rounded-xl border border-border bg-card p-4 text-left transition hover:border-primary hover:bg-muted"
            >
              <div className="text-xs uppercase tracking-wider text-muted-foreground">
                {s.key}
              </div>
              <div className="mt-1 text-base font-semibold">{s.label}</div>
              <div className="mt-3 text-xs text-primary">Run agent →</div>
            </button>
          ))}
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wider text-muted-foreground">
          Recent Agent Runs
        </h2>
        <div className="overflow-hidden rounded-xl border border-border">
          <table className="w-full text-sm">
            <thead className="bg-muted text-muted-foreground">
              <tr>
                <th className="px-4 py-2 text-left">Agent</th>
                <th className="px-4 py-2 text-left">Status</th>
                <th className="px-4 py-2 text-left">Created</th>
              </tr>
            </thead>
            <tbody>
              {runs.length === 0 && (
                <tr>
                  <td
                    colSpan={3}
                    className="px-4 py-6 text-center text-muted-foreground"
                  >
                    No runs yet — trigger an agent above.
                  </td>
                </tr>
              )}
              {runs.map((r) => (
                <tr key={r.id} className="border-t border-border">
                  <td className="px-4 py-2 font-medium">{r.agent_type}</td>
                  <td className="px-4 py-2">
                    <StatusBadge status={r.status} />
                  </td>
                  <td className="px-4 py-2 text-muted-foreground">
                    {new Date(r.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}

function StatusBadge({ status }: { status: string }) {
  const color =
    status === "succeeded"
      ? "bg-green-500/15 text-green-500"
      : status === "failed"
      ? "bg-red-500/15 text-red-500"
      : status === "running"
      ? "bg-blue-500/15 text-blue-500"
      : "bg-muted text-muted-foreground";
  return (
    <span className={`rounded px-2 py-0.5 text-xs ${color}`}>{status}</span>
  );
}

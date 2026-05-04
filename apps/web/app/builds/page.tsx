"use client";

import { useEffect, useRef, useState } from "react";

import { apiFetch, getToken } from "@/lib/api";

type BuildRun = {
  id: string;
  repository_id: string;
  git_ref: string;
  pr_number: number | null;
  status: string;
  language: string | null;
  summary: string | null;
  build_exit_code: number | null;
  test_exit_code: number | null;
  tests_passed: number;
  tests_failed: number;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
};

type BuildLogs = {
  id: string;
  status: string;
  build_logs: string | null;
  test_logs: string | null;
};

type Repo = { id: string; full_name: string; default_branch: string };

const STATUS_STYLES: Record<string, string> = {
  pending: "bg-amber-100 text-amber-800",
  running: "bg-sky-100 text-sky-800",
  succeeded: "bg-emerald-100 text-emerald-800",
  failed: "bg-red-100 text-red-800",
};

export default function BuildsPage() {
  const [builds, setBuilds] = useState<BuildRun[]>([]);
  const [repos, setRepos] = useState<Repo[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<BuildLogs | null>(null);
  const [repoId, setRepoId] = useState("");
  const [gitRef, setGitRef] = useState("main");
  const [triggering, setTriggering] = useState(false);
  const esRef = useRef<EventSource | null>(null);

  async function load() {
    try {
      setError(null);
      const [b, r] = await Promise.all([
        apiFetch<BuildRun[]>("/v1/builds"),
        apiFetch<{ repositories: Repo[] }>(
          "/v1/projects",
        ).catch(() => ({ repositories: [] as Repo[] })),
      ]);
      setBuilds(b);
      // Best-effort: list repositories from any project response shape.
      try {
        const projects = (await apiFetch<any[]>("/v1/projects")) as any[];
        const flat: Repo[] = [];
        for (const p of projects || []) {
          for (const repo of p.repositories || []) flat.push(repo);
        }
        setRepos(flat);
      } catch {
        setRepos((r as any).repositories || []);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    load();
    const token = getToken();
    if (!token) return;
    const es = new EventSource(`/api/v1/events/stream`);
    es.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data);
        if (data.agent_type === "build_test" || data.type?.includes("agent.run")) {
          load();
        }
      } catch {}
    };
    esRef.current = es;
    return () => {
      es.close();
    };
  }, []);

  async function trigger(e: React.FormEvent) {
    e.preventDefault();
    if (!repoId) return;
    setTriggering(true);
    setError(null);
    try {
      await apiFetch("/v1/builds", {
        method: "POST",
        body: JSON.stringify({ repository_id: repoId, git_ref: gitRef }),
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setTriggering(false);
    }
  }

  async function showLogs(id: string) {
    try {
      const data = await apiFetch<BuildLogs>(`/v1/builds/${id}`);
      setSelected(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-6 py-10 space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Builds & Tests</h1>
        <p className="text-sm text-muted-foreground mt-1">
          BuildTestAgent runs for every PR and on demand.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <form
        onSubmit={trigger}
        className="flex flex-wrap items-end gap-3 rounded-lg border border-border bg-card p-4"
      >
        <div className="flex-1 min-w-[260px]">
          <label className="block text-xs font-medium mb-1">Repository</label>
          <select
            required
            value={repoId}
            onChange={(e) => setRepoId(e.target.value)}
            className="w-full rounded-md border border-border px-3 py-2 text-sm"
          >
            <option value="">Select a repository</option>
            {repos.map((r) => (
              <option key={r.id} value={r.id}>
                {r.full_name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Branch / Ref</label>
          <input
            value={gitRef}
            onChange={(e) => setGitRef(e.target.value)}
            className="rounded-md border border-border px-3 py-2 text-sm"
            placeholder="main"
          />
        </div>
        <button
          type="submit"
          disabled={triggering}
          className="rounded-md bg-foreground px-4 py-2 text-sm font-medium text-background disabled:opacity-50"
        >
          {triggering ? "Queuing..." : "Run build & tests"}
        </button>
      </form>

      <section>
        <h2 className="text-lg font-semibold mb-3">Recent runs</h2>
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <table className="w-full text-sm">
            <thead className="border-b border-border bg-muted/30 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-2 text-left">Status</th>
                <th className="px-4 py-2 text-left">Ref</th>
                <th className="px-4 py-2 text-left">Lang</th>
                <th className="px-4 py-2 text-left">Tests</th>
                <th className="px-4 py-2 text-left">Summary</th>
                <th className="px-4 py-2 text-left">Created</th>
                <th className="px-4 py-2"></th>
              </tr>
            </thead>
            <tbody>
              {builds.map((b) => (
                <tr key={b.id} className="border-b border-border last:border-0">
                  <td className="px-4 py-2">
                    <span
                      className={`rounded px-2 py-0.5 text-xs ${
                        STATUS_STYLES[b.status] || "bg-muted text-foreground"
                      }`}
                    >
                      {b.status}
                    </span>
                  </td>
                  <td className="px-4 py-2 font-mono text-xs">
                    {b.git_ref}
                    {b.pr_number ? ` (#${b.pr_number})` : ""}
                  </td>
                  <td className="px-4 py-2">{b.language || "—"}</td>
                  <td className="px-4 py-2">
                    <span className="text-emerald-700">{b.tests_passed}</span>
                    {" / "}
                    <span className="text-red-700">{b.tests_failed}</span>
                  </td>
                  <td className="px-4 py-2 text-muted-foreground truncate max-w-[280px]">
                    {b.summary || "—"}
                  </td>
                  <td className="px-4 py-2 text-muted-foreground text-xs">
                    {new Date(b.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-2 text-right">
                    <button
                      onClick={() => showLogs(b.id)}
                      className="text-sm text-foreground underline"
                    >
                      Logs
                    </button>
                  </td>
                </tr>
              ))}
              {builds.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-6 text-center text-muted-foreground">
                    No builds yet — trigger one above.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {selected && (
        <section className="rounded-lg border border-border bg-card p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-base font-semibold">
              Build logs · status:{" "}
              <span className="font-mono text-sm">{selected.status}</span>
            </h3>
            <button
              onClick={() => setSelected(null)}
              className="text-xs text-muted-foreground hover:underline"
            >
              Close
            </button>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <h4 className="text-xs font-semibold uppercase mb-1">Build</h4>
              <pre className="max-h-[400px] overflow-auto whitespace-pre-wrap rounded bg-black/95 p-3 text-xs text-emerald-200">
                {selected.build_logs || "—"}
              </pre>
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase mb-1">Tests</h4>
              <pre className="max-h-[400px] overflow-auto whitespace-pre-wrap rounded bg-black/95 p-3 text-xs text-emerald-200">
                {selected.test_logs || "—"}
              </pre>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}

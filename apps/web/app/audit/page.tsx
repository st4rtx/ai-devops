"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

type AuditRow = {
  id: string;
  actor_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  payload: Record<string, unknown>;
  created_at: string;
};

export default function AuditPage() {
  const [rows, setRows] = useState<AuditRow[]>([]);
  const [action, setAction] = useState("");
  const [resourceType, setResourceType] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<AuditRow | null>(null);

  async function load() {
    try {
      setError(null);
      const params = new URLSearchParams();
      if (action) params.set("action", action);
      if (resourceType) params.set("resource_type", resourceType);
      const data = await apiFetch<AuditRow[]>(
        `/v1/audit${params.toString() ? `?${params}` : ""}`,
      );
      setRows(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="mx-auto max-w-6xl px-6 py-10 space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Audit log</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Every state-changing action is recorded here. Admin and owner only.
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <input
          value={action}
          onChange={(e) => setAction(e.target.value)}
          placeholder="action (e.g. post.projects)"
          className="rounded-md border border-border px-3 py-2 text-sm flex-1 min-w-[220px]"
        />
        <input
          value={resourceType}
          onChange={(e) => setResourceType(e.target.value)}
          placeholder="resource type (e.g. projects)"
          className="rounded-md border border-border px-3 py-2 text-sm flex-1 min-w-[220px]"
        />
        <button
          onClick={load}
          className="rounded-md bg-foreground px-4 py-2 text-sm text-background"
        >
          Filter
        </button>
      </div>

      {error && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-lg border border-border bg-card">
        <table className="w-full text-sm">
          <thead className="border-b border-border bg-muted/30 text-xs uppercase text-muted-foreground">
            <tr>
              <th className="px-4 py-2 text-left">When</th>
              <th className="px-4 py-2 text-left">Action</th>
              <th className="px-4 py-2 text-left">Resource</th>
              <th className="px-4 py-2 text-left">Actor</th>
              <th className="px-4 py-2"></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="border-b border-border last:border-0">
                <td className="px-4 py-2 font-mono text-xs text-muted-foreground">
                  {new Date(r.created_at).toLocaleString()}
                </td>
                <td className="px-4 py-2 font-medium">{r.action}</td>
                <td className="px-4 py-2 text-muted-foreground">
                  {r.resource_type}
                  {r.resource_id ? `/${r.resource_id.slice(0, 8)}` : ""}
                </td>
                <td className="px-4 py-2 font-mono text-xs">
                  {r.actor_id ? r.actor_id.slice(0, 8) : "—"}
                </td>
                <td className="px-4 py-2 text-right">
                  <button
                    className="text-xs underline"
                    onClick={() => setSelected(r)}
                  >
                    Details
                  </button>
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-6 text-center text-muted-foreground"
                >
                  No entries.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {selected && (
        <div className="rounded-lg border border-border bg-card p-5">
          <div className="flex items-start justify-between">
            <div>
              <h2 className="text-base font-semibold">{selected.action}</h2>
              <p className="text-xs text-muted-foreground mt-1">
                {selected.resource_type}
                {selected.resource_id ? ` / ${selected.resource_id}` : ""} ·{" "}
                {new Date(selected.created_at).toLocaleString()}
              </p>
            </div>
            <button
              onClick={() => setSelected(null)}
              className="text-xs text-muted-foreground hover:underline"
            >
              Close
            </button>
          </div>
          <pre className="mt-3 max-h-[400px] overflow-auto rounded bg-black/95 p-3 text-xs text-emerald-200">
            {JSON.stringify(selected.payload, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

type Integration = {
  id: string;
  login: string;
  metadata: { avatar_url?: string; name?: string };
};

type Repo = {
  external_id: string;
  full_name: string;
  private: boolean;
  default_branch: string;
  description: string | null;
};

export default function GitHubIntegrationPage() {
  const [integrations, setIntegrations] = useState<Integration[]>([]);
  const [repos, setRepos] = useState<Repo[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [linking, setLinking] = useState<string | null>(null);

  async function load() {
    try {
      const list = await apiFetch<Integration[]>("/v1/integrations/github");
      setIntegrations(list);
      if (list[0] && !activeId) setActiveId(list[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    if (!activeId) return;
    apiFetch<Repo[]>(`/v1/integrations/github/${activeId}/repos`)
      .then(setRepos)
      .catch((err) => setError(err.message));
  }, [activeId]);

  async function connect() {
    try {
      const res = await apiFetch<{ url: string }>("/v1/integrations/github/authorize");
      window.location.href = res.url;
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function link(repo: Repo) {
    if (!activeId) return;
    setLinking(repo.external_id);
    try {
      const slug = repo.full_name.toLowerCase().replace(/[^a-z0-9-]+/g, "-");
      await apiFetch("/v1/integrations/github/link", {
        method: "POST",
        body: JSON.stringify({
          integration_id: activeId,
          project_slug: slug,
          project_name: repo.full_name,
          external_id: repo.external_id,
          full_name: repo.full_name,
          default_branch: repo.default_branch,
        }),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLinking(null);
    }
  }

  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <header className="mb-8 flex items-center justify-between">
        <div>
          <p className="text-xs uppercase tracking-wider text-muted-foreground">Integrations</p>
          <h1 className="text-3xl font-semibold">GitHub</h1>
        </div>
        <button
          onClick={connect}
          className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground"
        >
          Connect GitHub
        </button>
      </header>

      {error && (
        <p className="mb-4 rounded border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">
          {error}
        </p>
      )}

      <section className="mb-6">
        <h2 className="mb-2 text-sm font-medium text-muted-foreground">Connected accounts</h2>
        {integrations.length === 0 ? (
          <p className="text-sm text-muted-foreground">No GitHub account connected yet.</p>
        ) : (
          <div className="flex gap-3">
            {integrations.map((i) => (
              <button
                key={i.id}
                onClick={() => setActiveId(i.id)}
                className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm ${
                  i.id === activeId ? "border-primary bg-muted" : "border-border bg-card"
                }`}
              >
                {i.metadata.avatar_url && (
                  <img src={i.metadata.avatar_url} className="h-5 w-5 rounded-full" alt="" />
                )}
                @{i.login}
              </button>
            ))}
          </div>
        )}
      </section>

      <section>
        <h2 className="mb-2 text-sm font-medium text-muted-foreground">Repositories</h2>
        <div className="overflow-hidden rounded-xl border border-border">
          <table className="w-full text-sm">
            <thead className="bg-muted text-muted-foreground">
              <tr>
                <th className="px-4 py-2 text-left">Repo</th>
                <th className="px-4 py-2 text-left">Branch</th>
                <th className="px-4 py-2 text-left">Visibility</th>
                <th className="px-4 py-2 text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {repos.length === 0 && (
                <tr>
                  <td colSpan={4} className="px-4 py-6 text-center text-muted-foreground">
                    {activeId ? "Loading..." : "Connect a GitHub account to view repos."}
                  </td>
                </tr>
              )}
              {repos.map((r) => (
                <tr key={r.external_id} className="border-t border-border">
                  <td className="px-4 py-2 font-medium">{r.full_name}</td>
                  <td className="px-4 py-2 text-muted-foreground">{r.default_branch}</td>
                  <td className="px-4 py-2 text-muted-foreground">
                    {r.private ? "private" : "public"}
                  </td>
                  <td className="px-4 py-2 text-right">
                    <button
                      onClick={() => link(r)}
                      disabled={linking === r.external_id}
                      className="rounded border border-border bg-card px-2 py-1 text-xs hover:bg-muted disabled:opacity-50"
                    >
                      {linking === r.external_id ? "Linking..." : "Enable AI Review"}
                    </button>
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

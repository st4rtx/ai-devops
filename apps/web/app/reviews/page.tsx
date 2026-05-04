"use client";

import { useEffect, useState } from "react";

import { apiFetch, getToken } from "@/lib/api";

type Review = {
  id: string;
  pr_number: number;
  pr_title: string;
  pr_url: string;
  status: string;
  summary: string | null;
  score: number | null;
  findings: { severity: string; category: string; file: string; message: string }[];
  posted_comment_url: string | null;
  created_at: string;
};

export default function ReviewsPage() {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setReviews(await apiFetch<Review[]>("/v1/reviews"));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    load();
    // Subscribe to SSE updates
    const token = getToken();
    if (!token) return;
    const url = `/api/v1/events/stream`;
    // EventSource cannot send headers, so we pass token via query if needed in prod.
    // For local dev with proxy, this works since cookies/proxy can pass through.
    const es = new EventSource(url);
    es.addEventListener("agent.run.finished", (e) => {
      const data = JSON.parse((e as MessageEvent).data);
      if (data.agent_type === "code_review") load();
    });
    return () => es.close();
  }, []);

  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <header className="mb-8">
        <p className="text-xs uppercase tracking-wider text-muted-foreground">Code Review</p>
        <h1 className="text-3xl font-semibold">Pull Request Reviews</h1>
      </header>

      {error && (
        <p className="mb-4 rounded border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">
          {error}
        </p>
      )}

      {reviews.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          No reviews yet. Connect GitHub and open a pull request — the AI will review it
          automatically.
        </p>
      ) : (
        <ul className="space-y-3">
          {reviews.map((r) => (
            <li key={r.id} className="rounded-xl border border-border bg-card p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <a
                    href={r.pr_url}
                    target="_blank"
                    rel="noreferrer"
                    className="font-medium hover:underline"
                  >
                    #{r.pr_number} · {r.pr_title}
                  </a>
                  <p className="mt-1 text-sm text-muted-foreground">{r.summary}</p>
                </div>
                <div className="text-right">
                  <ScoreBadge score={r.score} />
                  <div className="mt-1 text-xs text-muted-foreground">
                    {new Date(r.created_at).toLocaleString()}
                  </div>
                </div>
              </div>
              {r.findings.length > 0 && (
                <ul className="mt-3 space-y-1 text-sm">
                  {r.findings.slice(0, 5).map((f, i) => (
                    <li key={i} className="text-muted-foreground">
                      <span
                        className={`mr-2 rounded px-1.5 py-0.5 text-xs ${severityClass(f.severity)}`}
                      >
                        {f.severity}
                      </span>
                      <code className="text-xs">{f.file}</code> — {f.message}
                    </li>
                  ))}
                </ul>
              )}
              {r.posted_comment_url && (
                <a
                  href={r.posted_comment_url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-3 inline-block text-xs text-primary hover:underline"
                >
                  View comment on GitHub →
                </a>
              )}
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}

function ScoreBadge({ score }: { score: number | null }) {
  if (score == null) return <span className="text-xs text-muted-foreground">—</span>;
  const cls =
    score >= 80
      ? "bg-green-500/15 text-green-500"
      : score >= 50
      ? "bg-yellow-500/15 text-yellow-500"
      : "bg-red-500/15 text-red-500";
  return <span className={`rounded px-2 py-1 text-xs font-semibold ${cls}`}>{score}/100</span>;
}

function severityClass(sev: string) {
  switch (sev?.toLowerCase()) {
    case "critical":
      return "bg-red-500/15 text-red-500";
    case "high":
      return "bg-orange-500/15 text-orange-500";
    case "medium":
      return "bg-yellow-500/15 text-yellow-500";
    case "low":
      return "bg-blue-500/15 text-blue-500";
    default:
      return "bg-muted text-muted-foreground";
  }
}

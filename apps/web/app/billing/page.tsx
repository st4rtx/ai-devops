"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

type Plan = {
  code: string;
  name: string;
  price_usd_per_month: number;
  monthly_agent_runs: number;
  monthly_build_minutes: number;
  seats: number;
  features: string[];
};

type Current = {
  plan: Plan;
  usage: Record<string, number>;
  period_start: string;
  period_end: string;
  over_limit: Record<string, boolean>;
};

export default function BillingPage() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [current, setCurrent] = useState<Current | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setError(null);
      const [p, c] = await Promise.all([
        apiFetch<Plan[]>("/v1/billing/plans"),
        apiFetch<Current>("/v1/billing/current"),
      ]);
      setPlans(p);
      setCurrent(c);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function changePlan(code: string) {
    if (!current) return;
    if (code === current.plan.code) return;
    if (!confirm(`Switch to ${code}?`)) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch("/v1/billing/change-plan", {
        method: "POST",
        body: JSON.stringify({ code }),
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-6 py-10 space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Billing</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Manage your plan and watch usage.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {current && (
        <section className="rounded-lg border border-border bg-card p-5 space-y-4">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div>
              <h2 className="text-lg font-semibold">
                Current plan: {current.plan.name}
              </h2>
              <p className="text-xs text-muted-foreground">
                Period {new Date(current.period_start).toLocaleDateString()} —{" "}
                {new Date(current.period_end).toLocaleDateString()}
              </p>
            </div>
            <div className="text-2xl font-semibold">
              ${current.plan.price_usd_per_month}
              <span className="text-sm text-muted-foreground"> / mo</span>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <UsageCard
              label="Agent runs"
              used={current.usage.agent_run || 0}
              limit={current.plan.monthly_agent_runs}
              over={current.over_limit.agent_runs}
            />
            <UsageCard
              label="Build minutes"
              used={current.usage.build_minute || 0}
              limit={current.plan.monthly_build_minutes}
              over={current.over_limit.build_minutes}
            />
            <UsageCard
              label="Seats"
              used={current.usage.seat || 0}
              limit={current.plan.seats}
              over={false}
            />
          </div>
        </section>
      )}

      <section>
        <h3 className="text-sm font-semibold mb-3 uppercase tracking-wide">
          Available plans
        </h3>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {plans.map((p) => {
            const isCurrent = current?.plan.code === p.code;
            return (
              <div
                key={p.code}
                className={`rounded-lg border p-5 ${
                  isCurrent
                    ? "border-foreground bg-card"
                    : "border-border bg-card"
                }`}
              >
                <h4 className="text-base font-semibold">{p.name}</h4>
                <p className="mt-1 text-xl font-semibold">
                  ${p.price_usd_per_month}
                  <span className="text-xs text-muted-foreground"> / mo</span>
                </p>
                <ul className="mt-3 space-y-1 text-xs text-foreground">
                  {p.features.map((f) => (
                    <li key={f}>• {f}</li>
                  ))}
                  <li className="text-muted-foreground">
                    {p.monthly_agent_runs === 0
                      ? "Unlimited agent runs"
                      : `${p.monthly_agent_runs.toLocaleString()} agent runs / mo`}
                  </li>
                  <li className="text-muted-foreground">{p.seats} seats</li>
                </ul>
                <button
                  disabled={isCurrent || busy}
                  onClick={() => changePlan(p.code)}
                  className="mt-4 w-full rounded-md bg-foreground px-3 py-1.5 text-sm text-background disabled:opacity-50"
                >
                  {isCurrent ? "Current" : "Switch"}
                </button>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}

function UsageCard({
  label,
  used,
  limit,
  over,
}: {
  label: string;
  used: number;
  limit: number;
  over: boolean;
}) {
  const pct = limit === 0 ? 0 : Math.min(100, Math.round((used / limit) * 100));
  const color = over
    ? "bg-red-500"
    : pct > 80
      ? "bg-amber-500"
      : "bg-emerald-500";
  return (
    <div className="rounded-md border border-border p-4">
      <p className="text-xs text-muted-foreground uppercase tracking-wide">
        {label}
      </p>
      <p className="text-lg font-semibold mt-1">
        {used.toLocaleString()}
        <span className="text-xs text-muted-foreground">
          {limit === 0 ? " / ∞" : ` / ${limit.toLocaleString()}`}
        </span>
      </p>
      <div className="mt-2 h-1.5 w-full rounded-full bg-muted">
        <div
          className={`h-1.5 rounded-full ${color}`}
          style={{ width: `${limit === 0 ? 5 : pct}%` }}
        />
      </div>
    </div>
  );
}

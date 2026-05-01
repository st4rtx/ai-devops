import Link from "next/link";

export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col items-center justify-center px-6 py-16 text-center">
      <span className="rounded-full border border-border bg-muted px-3 py-1 text-xs uppercase tracking-wider text-muted-foreground">
        Multi-tenant · Agent-driven
      </span>
      <h1 className="mt-6 text-balance text-5xl font-bold leading-tight tracking-tight md:text-6xl">
        AI-DevOps Platform
      </h1>
      <p className="mt-4 max-w-2xl text-balance text-lg text-muted-foreground">
        Plan, code, build, ship, and operate — all powered by AI agents that
        live in your private workspace.
      </p>
      <div className="mt-10 flex flex-wrap items-center justify-center gap-3">
        <Link
          href="/register"
          className="rounded-lg bg-primary px-5 py-3 text-sm font-medium text-primary-foreground hover:opacity-95"
        >
          Create your workspace
        </Link>
        <Link
          href="/login"
          className="rounded-lg border border-border bg-card px-5 py-3 text-sm font-medium hover:bg-muted"
        >
          Sign in
        </Link>
      </div>

      <section className="mt-20 grid w-full grid-cols-1 gap-4 text-left md:grid-cols-3">
        {[
          {
            title: "Isolated by default",
            body: "Each company gets a dedicated DB schema, K8s namespace, storage bucket, and KMS key.",
          },
          {
            title: "Full DevOps cycle",
            body: "Plan → Code → Build → Test → Release → Deploy → Operate → Monitor → Feedback.",
          },
          {
            title: "Agents you can audit",
            body: "Every agent run is logged with input, steps, and output for replay and review.",
          },
        ].map((f) => (
          <div
            key={f.title}
            className="rounded-xl border border-border bg-card p-5"
          >
            <h3 className="text-base font-semibold">{f.title}</h3>
            <p className="mt-2 text-sm text-muted-foreground">{f.body}</p>
          </div>
        ))}
      </section>
    </main>
  );
}

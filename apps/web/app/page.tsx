"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { CONTENT, type Locale } from "@/lib/landing-content";

const STORAGE_KEY = "landing-locale";

export default function HomePage() {
  const [locale, setLocale] = useState<Locale>("fa");
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    const saved = (typeof window !== "undefined" &&
      window.localStorage.getItem(STORAGE_KEY)) as Locale | null;
    if (saved === "fa" || saved === "en") {
      setLocale(saved);
    } else {
      const lang = navigator.language || "en";
      setLocale(lang.toLowerCase().startsWith("fa") ? "fa" : "en");
    }
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!mounted) return;
    window.localStorage.setItem(STORAGE_KEY, locale);
    document.documentElement.lang = locale === "fa" ? "fa" : "en";
    document.documentElement.dir = locale === "fa" ? "rtl" : "ltr";
    document.title = CONTENT[locale].meta.title;
  }, [locale, mounted]);

  const t = useMemo(() => CONTENT[locale], [locale]);
  const dir = locale === "fa" ? "rtl" : "ltr";
  const fontClass =
    locale === "fa"
      ? "font-[Vazirmatn,'IRANSansX',ui-sans-serif,system-ui]"
      : "";

  return (
    <div dir={dir} className={`bg-background text-foreground ${fontClass}`}>
      {/* ============ NAV ============ */}
      <header className="sticky top-0 z-40 border-b border-border bg-background/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <Link href="/" className="flex items-center gap-2">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-primary text-primary-foreground font-bold">
              ⚡
            </span>
            <span className="text-base font-semibold tracking-tight">
              AI-DevOps
            </span>
          </Link>
          <nav className="hidden items-center gap-6 text-sm text-muted-foreground md:flex">
            <a href="#features" className="hover:text-foreground">
              {t.nav.features}
            </a>
            <a href="#phases" className="hover:text-foreground">
              {t.nav.phases}
            </a>
            <a href="#how" className="hover:text-foreground">
              {t.nav.howToUse}
            </a>
            <a href="#pricing" className="hover:text-foreground">
              {t.nav.pricing}
            </a>
            <a href="#faq" className="hover:text-foreground">
              {t.nav.faq}
            </a>
          </nav>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setLocale(locale === "fa" ? "en" : "fa")}
              className="rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium hover:bg-muted"
              aria-label="switch language"
            >
              {t.nav.switchTo}
            </button>
            <Link
              href="/login"
              className="hidden rounded-md border border-border bg-card px-3 py-1.5 text-sm font-medium hover:bg-muted sm:inline-block"
            >
              {t.nav.signIn}
            </Link>
            <Link
              href="/register"
              className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground hover:opacity-95"
            >
              {t.nav.getStarted}
            </Link>
          </div>
        </div>
      </header>

      {/* ============ HERO ============ */}
      <section className="relative overflow-hidden">
        <div
          aria-hidden
          className="absolute inset-x-0 top-0 -z-10 h-[400px] bg-gradient-to-b from-primary/10 via-transparent to-transparent"
        />
        <div className="mx-auto max-w-6xl px-6 py-20 text-center md:py-28">
          <span className="inline-block rounded-full border border-border bg-card px-3 py-1 text-xs uppercase tracking-wider text-muted-foreground">
            {t.hero.eyebrow}
          </span>
          <h1 className="mt-6 text-balance text-4xl font-bold leading-tight tracking-tight md:text-6xl">
            {t.hero.title}{" "}
            <span className="bg-gradient-to-r from-primary to-accent bg-clip-text text-transparent">
              {t.hero.titleAccent}
            </span>
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-balance text-base text-muted-foreground md:text-lg">
            {t.hero.subtitle}
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/register"
              className="rounded-lg bg-primary px-6 py-3 text-sm font-medium text-primary-foreground shadow-sm hover:opacity-95"
            >
              {t.hero.primaryCta}
            </Link>
            <Link
              href="/login"
              className="rounded-lg border border-border bg-card px-6 py-3 text-sm font-medium hover:bg-muted"
            >
              {t.hero.secondaryCta}
            </Link>
          </div>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-2 text-xs text-muted-foreground">
            {t.hero.badges.map((b) => (
              <span
                key={b}
                className="rounded-full border border-border bg-card px-3 py-1"
              >
                ✓ {b}
              </span>
            ))}
          </div>
        </div>

        {/* Trust strip */}
        <div className="mx-auto max-w-6xl px-6 pb-16">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {t.trust.items.map((item) => (
              <div
                key={item.title}
                className="rounded-xl border border-border bg-card p-5"
              >
                <h3 className="text-sm font-semibold">{item.title}</h3>
                <p className="mt-2 text-sm text-muted-foreground">
                  {item.body}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ============ FEATURES ============ */}
      <section id="features" className="border-t border-border bg-muted/20">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <SectionHeading title={t.features.title} subtitle={t.features.subtitle} />
          <div className="mt-12 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {t.features.items.map((f) => (
              <div
                key={f.title}
                className="group rounded-xl border border-border bg-card p-6 transition hover:border-primary/40 hover:shadow-sm"
              >
                <span className="inline-block rounded-md bg-primary/10 px-2 py-0.5 text-[11px] font-medium uppercase tracking-wider text-primary">
                  {f.tag}
                </span>
                <h3 className="mt-3 text-lg font-semibold">{f.title}</h3>
                <p className="mt-2 text-sm text-muted-foreground">{f.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ============ PHASES ============ */}
      <section id="phases" className="border-t border-border">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <SectionHeading title={t.phases.title} subtitle={t.phases.subtitle} />
          <div className="mt-12 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {t.phases.items.map((p) => (
              <div
                key={p.number}
                className="rounded-xl border border-border bg-card p-5"
              >
                <div className="flex items-center gap-3">
                  <span className="grid h-8 w-8 place-items-center rounded-full bg-primary text-sm font-bold text-primary-foreground">
                    {p.number}
                  </span>
                  <div>
                    <h3 className="text-sm font-semibold">{p.name}</h3>
                    <p className="text-xs text-muted-foreground">
                      {p.tagline}
                    </p>
                  </div>
                </div>
                <ul className="mt-4 space-y-1.5 text-sm text-foreground/90">
                  {p.points.map((pt) => (
                    <li key={pt} className="flex gap-2">
                      <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary/70" />
                      <span>{pt}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ============ AGENTS ============ */}
      <section className="border-t border-border bg-muted/20">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <SectionHeading title={t.agents.title} subtitle={t.agents.subtitle} />
          <div className="mt-12 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {t.agents.items.map((a) => (
              <div
                key={a.name}
                className="rounded-xl border border-border bg-card p-5"
              >
                <div className="flex items-center gap-3">
                  <span className="grid h-10 w-10 place-items-center rounded-lg bg-gradient-to-br from-primary to-accent text-lg text-primary-foreground">
                    🤖
                  </span>
                  <div>
                    <h3 className="text-sm font-semibold">{a.name}</h3>
                    <p className="text-xs text-muted-foreground">{a.role}</p>
                  </div>
                </div>
                <p className="mt-3 text-sm text-foreground/90">{a.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ============ HOW TO USE ============ */}
      <section id="how" className="border-t border-border">
        <div className="mx-auto max-w-5xl px-6 py-20">
          <SectionHeading
            title={t.howToUse.title}
            subtitle={t.howToUse.subtitle}
          />
          <ol className="mt-12 space-y-4">
            {t.howToUse.steps.map((s) => (
              <li
                key={s.step}
                className="rounded-xl border border-border bg-card p-5"
              >
                <div className="flex gap-4">
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-primary text-sm font-bold text-primary-foreground">
                    {s.step}
                  </span>
                  <div className="flex-1">
                    <h3 className="text-base font-semibold">{s.title}</h3>
                    <p className="mt-1 text-sm text-muted-foreground">
                      {s.body}
                    </p>
                    {s.cta && (
                      <Link
                        href="/register"
                        className="mt-3 inline-block text-sm font-medium text-primary hover:underline"
                      >
                        {s.cta} →
                      </Link>
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* ============ SECURITY ============ */}
      <section className="border-t border-border bg-muted/20">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <SectionHeading
            title={t.security.title}
            subtitle={t.security.subtitle}
          />
          <div className="mt-12 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {t.security.items.map((item) => (
              <div
                key={item.title}
                className="rounded-xl border border-border bg-card p-5"
              >
                <h3 className="text-sm font-semibold">{item.title}</h3>
                <p className="mt-2 text-sm text-muted-foreground">
                  {item.body}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ============ PRICING ============ */}
      <section id="pricing" className="border-t border-border">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <SectionHeading
            title={t.pricing.title}
            subtitle={t.pricing.subtitle}
          />
          <div className="mt-12 grid grid-cols-1 gap-4 md:grid-cols-3">
            {t.pricing.plans.map((p) => (
              <div
                key={p.code}
                className={`rounded-2xl border bg-card p-6 ${
                  p.featured
                    ? "border-primary shadow-lg shadow-primary/10"
                    : "border-border"
                }`}
              >
                {p.featured && (
                  <span className="mb-3 inline-block rounded-full bg-primary px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wider text-primary-foreground">
                    ★
                  </span>
                )}
                <h3 className="text-xl font-semibold">{p.name}</h3>
                <p className="mt-1 text-sm text-muted-foreground">{p.blurb}</p>
                <div className="mt-5">
                  <span className="text-4xl font-bold">
                    {p.price === 0 ? t.pricing.free : `$${p.price}`}
                  </span>
                  {p.price > 0 && (
                    <span className="ms-1 text-sm text-muted-foreground">
                      {t.pricing.perMonth}
                    </span>
                  )}
                </div>
                <ul className="mt-5 space-y-2 text-sm">
                  {p.features.map((f) => (
                    <li key={f} className="flex gap-2">
                      <span className="text-primary">✓</span>
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
                <Link
                  href="/register"
                  className={`mt-6 block rounded-lg px-4 py-2.5 text-center text-sm font-medium ${
                    p.featured
                      ? "bg-primary text-primary-foreground hover:opacity-95"
                      : "border border-border bg-card hover:bg-muted"
                  }`}
                >
                  {t.pricing.cta} {p.name}
                </Link>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ============ FAQ ============ */}
      <section id="faq" className="border-t border-border bg-muted/20">
        <div className="mx-auto max-w-3xl px-6 py-20">
          <SectionHeading title={t.faq.title} />
          <div className="mt-10 space-y-3">
            {t.faq.items.map((item, idx) => (
              <details
                key={idx}
                className="group rounded-xl border border-border bg-card p-5 [&_summary::-webkit-details-marker]:hidden"
              >
                <summary className="flex cursor-pointer items-center justify-between gap-4 text-sm font-semibold">
                  {item.q}
                  <span className="text-muted-foreground transition group-open:rotate-180">
                    ▾
                  </span>
                </summary>
                <p className="mt-3 text-sm text-muted-foreground">{item.a}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      {/* ============ FINAL CTA ============ */}
      <section className="border-t border-border">
        <div className="mx-auto max-w-4xl px-6 py-20 text-center">
          <h2 className="text-balance text-3xl font-bold tracking-tight md:text-4xl">
            {t.cta.title}
          </h2>
          <p className="mx-auto mt-3 max-w-xl text-balance text-base text-muted-foreground">
            {t.cta.body}
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/register"
              className="rounded-lg bg-primary px-6 py-3 text-sm font-medium text-primary-foreground shadow-sm hover:opacity-95"
            >
              {t.cta.primary}
            </Link>
            <a
              href="https://github.com/st4rtx/ai-devops"
              target="_blank"
              rel="noreferrer"
              className="rounded-lg border border-border bg-card px-6 py-3 text-sm font-medium hover:bg-muted"
            >
              {t.cta.secondary}
            </a>
          </div>
        </div>
      </section>

      {/* ============ FOOTER ============ */}
      <footer className="border-t border-border bg-muted/30">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-8 text-sm text-muted-foreground">
          <p>
            © {new Date().getFullYear()} AI-DevOps · {t.footer.rights}
          </p>
          <div className="flex items-center gap-5">
            <a
              href="https://github.com/st4rtx/ai-devops"
              target="_blank"
              rel="noreferrer"
              className="hover:text-foreground"
            >
              {t.footer.github}
            </a>
            <a
              href="https://github.com/st4rtx/ai-devops/tree/main/docs"
              target="_blank"
              rel="noreferrer"
              className="hover:text-foreground"
            >
              {t.footer.docs}
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}

function SectionHeading({
  title,
  subtitle,
}: {
  title: string;
  subtitle?: string;
}) {
  return (
    <div className="mx-auto max-w-3xl text-center">
      <h2 className="text-balance text-3xl font-bold tracking-tight md:text-4xl">
        {title}
      </h2>
      {subtitle && (
        <p className="mt-3 text-balance text-base text-muted-foreground">
          {subtitle}
        </p>
      )}
    </div>
  );
}

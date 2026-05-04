import Link from "next/link";

export default function Nav() {
  return (
    <nav className="border-b border-border bg-card">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3">
        <Link href="/dashboard" className="text-sm font-semibold">
          AI-DevOps
        </Link>
        <div className="flex gap-5 text-sm text-muted-foreground">
          <Link href="/dashboard" className="hover:text-foreground">
            Dashboard
          </Link>
          <Link href="/reviews" className="hover:text-foreground">
            Reviews
          </Link>
          <Link href="/builds" className="hover:text-foreground">
            Builds
          </Link>
          <Link href="/environments" className="hover:text-foreground">
            Environments
          </Link>
          <Link href="/monitoring" className="hover:text-foreground">
            Monitoring
          </Link>
          <Link href="/incidents" className="hover:text-foreground">
            Incidents
          </Link>
          <Link href="/audit" className="hover:text-foreground">
            Audit
          </Link>
          <Link href="/billing" className="hover:text-foreground">
            Billing
          </Link>
          <Link href="/integrations/github" className="hover:text-foreground">
            Integrations
          </Link>
          <Link href="/team" className="hover:text-foreground">
            Team
          </Link>
        </div>
      </div>
    </nav>
  );
}

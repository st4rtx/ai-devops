"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PUBLIC_PATHS = new Set(["/", "/login", "/register"]);

export default function Nav() {
  const pathname = usePathname() || "/";
  // Hide the app shell nav on public/marketing pages.
  if (PUBLIC_PATHS.has(pathname) || pathname.startsWith("/login")) {
    return null;
  }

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
          <Link href="/servers" className="hover:text-foreground">
            Servers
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

"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

type SSOConfig = {
  issuer: string | null;
  client_id: string | null;
  enabled: boolean;
};

export default function SsoSettingsPage() {
  const [issuer, setIssuer] = useState("");
  const [clientId, setClientId] = useState("");
  const [clientSecret, setClientSecret] = useState("");
  const [enabled, setEnabled] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setError(null);
      const cfg = await apiFetch<SSOConfig>("/v1/sso/config");
      setIssuer(cfg.issuer || "");
      setClientId(cfg.client_id || "");
      setEnabled(cfg.enabled);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      await apiFetch("/v1/sso/config", {
        method: "PUT",
        body: JSON.stringify({
          issuer,
          client_id: clientId,
          client_secret: clientSecret || "********",
          enabled,
        }),
      });
      setSuccess("Saved.");
      setClientSecret("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl px-6 py-10 space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Single Sign-On (OIDC)</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Connect Okta, Auth0, Azure AD, or Google Workspace to sign your team
          in. Owner-only.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {success && (
        <div className="rounded-md border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-800">
          {success}
        </div>
      )}

      <form
        onSubmit={save}
        className="space-y-4 rounded-lg border border-border bg-card p-5"
      >
        <div>
          <label className="text-xs font-semibold uppercase">Issuer URL</label>
          <input
            value={issuer}
            onChange={(e) => setIssuer(e.target.value)}
            placeholder="https://example.okta.com"
            className="mt-1 w-full rounded-md border border-border px-3 py-2 text-sm"
            required
          />
        </div>
        <div>
          <label className="text-xs font-semibold uppercase">Client ID</label>
          <input
            value={clientId}
            onChange={(e) => setClientId(e.target.value)}
            className="mt-1 w-full rounded-md border border-border px-3 py-2 text-sm"
            required
          />
        </div>
        <div>
          <label className="text-xs font-semibold uppercase">
            Client secret (leave blank to keep)
          </label>
          <input
            type="password"
            value={clientSecret}
            onChange={(e) => setClientSecret(e.target.value)}
            className="mt-1 w-full rounded-md border border-border px-3 py-2 text-sm"
          />
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={enabled}
            onChange={(e) => setEnabled(e.target.checked)}
          />
          Enable SSO login
        </label>
        <p className="text-xs text-muted-foreground">
          Redirect URI to whitelist in your IdP:{" "}
          <code className="font-mono">/api/v1/sso/callback</code>
        </p>
        <button
          disabled={busy}
          className="rounded-md bg-foreground px-4 py-2 text-sm text-background disabled:opacity-50"
        >
          {busy ? "Saving..." : "Save"}
        </button>
      </form>
    </div>
  );
}

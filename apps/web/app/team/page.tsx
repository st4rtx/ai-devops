"use client";

import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";

type Member = {
  user_id: string;
  email: string;
  full_name: string | null;
  role: string;
};

type Invitation = {
  id: string;
  email: string;
  role: string;
  token: string;
  expires_at: string;
  accepted_at: string | null;
};

const ROLES = ["viewer", "member", "admin", "owner"];

export default function TeamPage() {
  const [members, setMembers] = useState<Member[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("member");
  const [inviting, setInviting] = useState(false);

  async function load() {
    setError(null);
    try {
      const [m, i] = await Promise.all([
        apiFetch<Member[]>("/v1/members"),
        apiFetch<Invitation[]>("/v1/invitations"),
      ]);
      setMembers(m);
      setInvitations(i);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function changeRole(userId: string, role: string) {
    try {
      await apiFetch(`/v1/members/${userId}/role`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function removeMember(userId: string) {
    if (!confirm("Remove this member from the tenant?")) return;
    try {
      await apiFetch(`/v1/members/${userId}`, { method: "DELETE" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function createInvitation(e: React.FormEvent) {
    e.preventDefault();
    setInviting(true);
    setError(null);
    try {
      await apiFetch("/v1/invitations", {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role: inviteRole }),
      });
      setInviteEmail("");
      setInviteRole("member");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setInviting(false);
    }
  }

  if (loading) {
    return <div className="mx-auto max-w-6xl px-6 py-10 text-sm">Loading...</div>;
  }

  return (
    <div className="mx-auto max-w-6xl px-6 py-10 space-y-10">
      <div>
        <h1 className="text-2xl font-semibold">Team</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Manage members and invitations for this tenant.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <section>
        <h2 className="text-lg font-semibold mb-3">Invite a member</h2>
        <form
          onSubmit={createInvitation}
          className="flex flex-wrap items-end gap-3 rounded-lg border border-border bg-card p-4"
        >
          <div className="flex-1 min-w-[220px]">
            <label className="block text-xs font-medium mb-1">Email</label>
            <input
              type="email"
              required
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              className="w-full rounded-md border border-border px-3 py-2 text-sm"
              placeholder="user@example.com"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Role</label>
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value)}
              className="rounded-md border border-border px-3 py-2 text-sm"
            >
              {ROLES.filter((r) => r !== "owner").map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </div>
          <button
            type="submit"
            disabled={inviting}
            className="rounded-md bg-foreground px-4 py-2 text-sm font-medium text-background disabled:opacity-50"
          >
            {inviting ? "Inviting..." : "Send invite"}
          </button>
        </form>
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-3">
          Members ({members.length})
        </h2>
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <table className="w-full text-sm">
            <thead className="border-b border-border bg-muted/30 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-2 text-left">Email</th>
                <th className="px-4 py-2 text-left">Name</th>
                <th className="px-4 py-2 text-left">Role</th>
                <th className="px-4 py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {members.map((m) => (
                <tr key={m.user_id} className="border-b border-border last:border-0">
                  <td className="px-4 py-2">{m.email}</td>
                  <td className="px-4 py-2 text-muted-foreground">
                    {m.full_name || "—"}
                  </td>
                  <td className="px-4 py-2">
                    <select
                      value={m.role}
                      disabled={m.role === "owner"}
                      onChange={(e) => changeRole(m.user_id, e.target.value)}
                      className="rounded-md border border-border px-2 py-1 text-sm disabled:opacity-60"
                    >
                      {ROLES.map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="px-4 py-2 text-right">
                    {m.role !== "owner" && (
                      <button
                        onClick={() => removeMember(m.user_id)}
                        className="text-sm text-red-600 hover:underline"
                      >
                        Remove
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {members.length === 0 && (
                <tr>
                  <td
                    colSpan={4}
                    className="px-4 py-6 text-center text-muted-foreground"
                  >
                    No members yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-3">
          Pending invitations ({invitations.filter((i) => !i.accepted_at).length})
        </h2>
        <div className="overflow-hidden rounded-lg border border-border bg-card">
          <table className="w-full text-sm">
            <thead className="border-b border-border bg-muted/30 text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-4 py-2 text-left">Email</th>
                <th className="px-4 py-2 text-left">Role</th>
                <th className="px-4 py-2 text-left">Status</th>
                <th className="px-4 py-2 text-left">Expires</th>
                <th className="px-4 py-2 text-left">Token</th>
              </tr>
            </thead>
            <tbody>
              {invitations.map((i) => (
                <tr key={i.id} className="border-b border-border last:border-0">
                  <td className="px-4 py-2">{i.email}</td>
                  <td className="px-4 py-2">{i.role}</td>
                  <td className="px-4 py-2">
                    {i.accepted_at ? (
                      <span className="text-green-700">accepted</span>
                    ) : (
                      <span className="text-amber-700">pending</span>
                    )}
                  </td>
                  <td className="px-4 py-2 text-muted-foreground">
                    {new Date(i.expires_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-2 font-mono text-xs">
                    {i.token.slice(0, 12)}...
                  </td>
                </tr>
              ))}
              {invitations.length === 0 && (
                <tr>
                  <td
                    colSpan={5}
                    className="px-4 py-6 text-center text-muted-foreground"
                  >
                    No invitations yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

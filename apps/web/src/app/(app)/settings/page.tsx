"use client";

import { useEffect, useState, type FormEvent } from "react";

import { Alert, Button, Card, Field } from "@/components/ui";
import { api, ApiError, type Invite, type Member, type Workspace } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { DataControls } from "./data-controls";
import { WorkspaceAccess } from "./workspace-access";

export default function SettingsPage() {
  const { state, can } = useAuth();
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [members, setMembers] = useState<Member[]>([]);
  const [invites, setInvites] = useState<Invite[]>([]);
  const [shown, setShown] = useState<Invite | null>(null);

  useEffect(() => {
    api<Workspace[]>("/workspaces").then(setWorkspaces).catch(() => setError("Could not load workspaces."));
  }, []);

  const manage = can("manage_members");
  useEffect(() => {
    if (!manage) return;
    Promise.all([api<Member[]>("/members"), api<Invite[]>("/members/invites")])
      .then(([m, i]) => { setMembers(m); setInvites(i); }).catch(() => setError("Could not load members."));
  }, [manage]);

  if (state.status !== "authenticated") return null;
  const { me } = state;

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const f = new FormData(form);
    setBusy(true); setError(null); setShown(null);
    try {
      const made = await api<Invite>("/members/invites", { method: "POST", json: { email: String(f.get("email") ?? ""), role: String(f.get("role") ?? "member") } });
      setShown(made); setInvites(await api<Invite[]>("/members/invites")); form.reset();
    } catch (e) { setError(e instanceof ApiError ? e.message : "Could not send the invitation."); } finally { setBusy(false); }
  }
  async function act(fn: () => Promise<unknown>) {
    setError(null);
    try { await fn(); setMembers(await api<Member[]>("/members")); setInvites(await api<Invite[]>("/members/invites")); }
    catch (e) { setError(e instanceof ApiError ? e.message : "That did not work."); }
  }

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const name = String(new FormData(form).get("name") ?? "").trim();
    if (!name) return;
    setBusy(true);
    setError(null);
    try {
      const created = await api<Workspace>("/workspaces", { method: "POST", json: { name } });
      setWorkspaces((list) => [...list, created]);
      form.reset();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not create the workspace.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
      <Card title="Your account">
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div><dt className="text-fg-subtle">Name</dt><dd>{me.user.full_name}</dd></div>
          <div><dt className="text-fg-subtle">Email</dt><dd>{me.user.email}</dd></div>
          <div><dt className="text-fg-subtle">Company</dt><dd>{me.account.name}</dd></div>
          <div><dt className="text-fg-subtle">Your role</dt><dd className="capitalize">{me.role}</dd></div>
        </dl>
      </Card>
      <Card title="Workspaces">
        <ul className="divide-y divide-border text-sm">
          {workspaces.map((w) => (
            <li key={w.id} className="flex items-center justify-between py-2.5">
              <span>{w.name}{w.id === me.workspace.id && <span className="ml-2 text-xs text-fg-subtle">(current)</span>}</span>
              {w.is_default && <span className="text-xs text-fg-subtle">Default</span>}
            </li>
          ))}
        </ul>
        {can("manage_settings") ? (
          <form onSubmit={create} className="mt-4 flex items-end gap-3">
            <div className="flex-1"><Field id="ws-name" name="name" label="New workspace" maxLength={200} required /></div>
            <Button type="submit" disabled={busy}>Add</Button>
          </form>
        ) : (
          <p className="mt-4 text-sm text-fg-muted">Your role cannot create workspaces.</p>
        )}
        {error && <div className="mt-3"><Alert>{error}</Alert></div>}
        <p className="mt-4 text-xs text-fg-subtle">Switch workspace from the menu at the top of the page.</p>
      </Card>
      {can("manage_settings") && <DataControls workspaces={workspaces} currentId={me.workspace.id} />}
      {manage && members.length > 0 && <WorkspaceAccess workspaces={workspaces} members={members} />}
      {manage && (
        <Card title="Members">
          <ul className="divide-y divide-border text-sm">
            {members.map((m) => (
              <li key={m.membership_id} className="flex flex-wrap items-center justify-between gap-3 py-2.5">
                <span>{m.full_name} <span className="text-fg-subtle">{m.email}</span>{m.status !== "active" && <span className="ml-2 text-xs text-warn">{m.status}</span>}</span>
                {m.role === "owner" || m.user_id === me.user.id ? <span className="text-xs capitalize text-fg-subtle">{m.role}</span> : (
                  <span className="flex items-center gap-2">
                    <select aria-label={`Role for ${m.full_name}`} value={m.role} className="min-h-9 rounded-lg border border-border-strong bg-surface px-2 text-sm"
                      onChange={(e) => act(() => api(`/members/${m.membership_id}`, { method: "PATCH", json: { role: e.target.value } }))}>
                      <option value="admin">Admin</option><option value="member">Member</option><option value="viewer">Viewer</option>
                    </select>
                    {m.status === "active" && <Button variant="ghost" onClick={() => act(() => api(`/members/${m.membership_id}`, { method: "DELETE" }))}>Remove</Button>}
                  </span>
                )}
              </li>
            ))}
          </ul>
          <form onSubmit={invite} className="mt-4 grid gap-3 sm:grid-cols-[2fr_1fr_auto] sm:items-end">
            <Field id="inv-email" name="email" type="email" label="Invite by email" required />
            <div>
              <label htmlFor="inv-role" className="block text-sm font-medium">Role</label>
              <select id="inv-role" name="role" defaultValue="member" className="mt-1.5 block min-h-10 w-full rounded-lg border border-border-strong bg-surface px-2 text-sm">
                <option value="admin">Admin</option><option value="member">Member</option><option value="viewer">Viewer</option>
              </select>
            </div>
            <Button type="submit" disabled={busy}>Invite</Button>
          </form>
          {shown && (
            <div className="mt-3"><Alert tone="info">
              {shown.email_sent ? "Invitation emailed. " : "Email is not set up on this server, so nothing was sent. "}
              Link to share with {shown.email} (valid 7 days): <span className="break-all font-mono text-xs">{shown.invite_url}</span>
            </Alert></div>
          )}
          {invites.length > 0 && (
            <div className="mt-4">
              <h3 className="text-sm font-semibold">Pending invitations</h3>
              <ul className="mt-2 space-y-1 text-sm text-fg-muted">
                {invites.map((i) => (
                  <li key={i.id} className="flex items-center justify-between">
                    <span>{i.email} · {i.role}</span>
                    <Button variant="ghost" onClick={() => act(() => api(`/members/invites/${i.id}`, { method: "DELETE" }))}>Revoke</Button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}

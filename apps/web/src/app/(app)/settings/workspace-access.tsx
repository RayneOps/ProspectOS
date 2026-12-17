"use client";

import { useCallback, useEffect, useState } from "react";

import { Alert, Button, Card } from "@/components/ui";
import { api, ApiError, type Member, type Workspace } from "@/lib/api";

type Assigned = { user_id: string; email: string; full_name: string };

/** Who can open which workspace. Owners and Admins always see every workspace; Members and Viewers only the ones listed here. */
export function WorkspaceAccess({ workspaces, members }: { workspaces: Workspace[]; members: Member[] }) {
  const [wsId, setWsId] = useState(workspaces[0]?.id ?? "");
  const [assigned, setAssigned] = useState<Assigned[]>([]);
  const [pick, setPick] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => { if (wsId) setAssigned(await api<Assigned[]>(`/workspaces/${wsId}/members`)); }, [wsId]);
  useEffect(() => { if (!wsId && workspaces[0]) setWsId(workspaces[0].id); }, [workspaces, wsId]);
  useEffect(() => { load().catch(() => setError("Could not load who has access.")); }, [load]);

  const everyone = members.filter((m) => m.status === "active" && (m.role === "owner" || m.role === "admin"));
  const limited = members.filter((m) => m.status === "active" && m.role !== "owner" && m.role !== "admin");
  const free = limited.filter((m) => !assigned.some((a) => a.user_id === m.user_id));
  const run = async (fn: () => Promise<unknown>) => {
    setError(null);
    try { await fn(); await load(); setPick(""); } catch (e) { setError(e instanceof ApiError ? e.message : "That did not work."); }
  };

  return (
    <Card title="Workspace access">
      <p className="text-sm text-fg-muted">Owners and Admins can open every workspace. Members and Viewers can open only the workspaces assigned to them, so assign each client user to their own client workspace only.</p>
      <label className="mt-3 block text-sm" htmlFor="wa-ws">Workspace</label>
      <select id="wa-ws" className="min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm" value={wsId} onChange={(e) => setWsId(e.target.value)}>
        {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
      </select>
      <h3 className="mt-4 text-sm font-medium">Can open this workspace</h3>
      <ul className="divide-y divide-border text-sm">
        {everyone.map((m) => <li key={m.user_id} className="py-2">{m.full_name} ({m.email}) <span className="text-xs text-fg-subtle">· {m.role}, sees every workspace</span></li>)}
        {assigned.map((a) => {
          const role = limited.find((m) => m.user_id === a.user_id)?.role;
          return (
            <li key={a.user_id} className="flex items-center justify-between py-2">
              <span>{a.full_name} ({a.email}) <span className="text-xs text-fg-subtle">· {role ?? "member"}, assigned</span></span>
              <Button variant="ghost" onClick={() => run(() => api(`/workspaces/${wsId}/members/${a.user_id}`, { method: "DELETE" }))}>Remove</Button>
            </li>
          );
        })}
        {assigned.length === 0 && <li className="py-2 text-fg-muted">No Member or Viewer is assigned yet.</li>}
      </ul>
      {free.length > 0 && (
        <div className="mt-3 flex items-center gap-2">
          <select aria-label="Person to assign" className="min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm" value={pick} onChange={(e) => setPick(e.target.value)}>
            <option value="">Choose a person</option>{free.map((m) => <option key={m.user_id} value={m.user_id}>{m.full_name} ({m.role})</option>)}
          </select>
          <Button disabled={!pick} onClick={() => run(() => api(`/workspaces/${wsId}/members`, { method: "POST", json: { user_id: pick } }))}>Give access</Button>
        </div>
      )}
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
    </Card>
  );
}

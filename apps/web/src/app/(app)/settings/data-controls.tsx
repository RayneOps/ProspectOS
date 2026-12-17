"use client";

import { useEffect, useState } from "react";

import { Alert, Button, Card } from "@/components/ui";
import { api, ApiError, apiText, downloadFile, type Workspace } from "@/lib/api";

type Policy = { policy: { item: string; default: string; enforced: string }[]; note: string };

export function DataControls({ workspaces, currentId }: { workspaces: Workspace[]; currentId: string }) {
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [target, setTarget] = useState("");
  const [confirm, setConfirm] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api<Policy>("/data/retention").then(setPolicy).catch(() => undefined); }, []);
  const deletable = workspaces.filter((w) => !w.is_default && w.id !== currentId);

  async function exportAll() {
    setError(null);
    try {
      const text = await apiText("/data/export");
      const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
      const a = document.createElement("a"); a.href = url; a.download = "prospectos-export.json"; a.click(); URL.revokeObjectURL(url);
    } catch (e) { setError(e instanceof ApiError ? e.message : "Export failed."); }
  }
  async function remove() {
    setError(null); setMsg(null);
    try { await api(`/data/workspace/${target}`, { method: "DELETE", json: { confirm_name: confirm } }); setMsg("The workspace and everything in it was deleted."); setTarget(""); setConfirm(""); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Could not delete."); }
  }
  return (
    <Card title="Your data">
      <p className="text-sm text-fg-muted">Export everything in the current workspace, including contact details, as one file. Only Owners and Admins can do this.</p>
      <div className="mt-3 flex flex-wrap gap-2"><Button variant="secondary" onClick={exportAll}>Export everything (JSON)</Button><Button variant="secondary" onClick={() => downloadFile("/data/export/companies.csv", "companies.csv").catch(() => setError("Export failed."))}>Companies (CSV)</Button><Button variant="secondary" onClick={() => downloadFile("/data/export/people.csv", "people.csv").catch(() => setError("Export failed."))}>People (CSV)</Button></div>
      <h3 className="mt-5 text-sm font-medium">Delete a client workspace</h3>
      {deletable.length === 0 ? <p className="text-sm text-fg-muted">There is no other non-default workspace to delete. Switch to a different workspace first if you want to delete this one.</p> : (
        <div className="mt-2 space-y-2">
          <p className="text-sm text-fg-muted">This permanently deletes the workspace’s companies, people, assessments, drafts and pipeline. It cannot be undone. Export first if you may need it.</p>
          <select aria-label="Workspace to delete" className="min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm" value={target} onChange={(e) => { setTarget(e.target.value); setConfirm(""); }}>
            <option value="">Choose a workspace</option>{deletable.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
          </select>
          {target && (
            <div className="flex items-center gap-2">
              <input aria-label="Type the workspace name to confirm" placeholder="Type the workspace name to confirm" className="min-h-10 w-64 rounded-lg border border-border-strong bg-surface px-2 text-sm" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
              <Button variant="secondary" disabled={confirm !== workspaces.find((w) => w.id === target)?.name} onClick={remove}>Delete permanently</Button>
            </div>
          )}
        </div>
      )}
      {msg && <div className="mt-3"><Alert tone="info">{msg}</Alert></div>}
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
      {policy && (
        <>
          <h3 className="mt-5 text-sm font-medium">Retention</h3>
          <ul className="mt-1 space-y-1 text-xs text-fg-muted">{policy.policy.map((p) => <li key={p.item}><strong className="font-medium text-fg">{p.item}:</strong> {p.default} <em>{p.enforced}</em></li>)}</ul>
          <p className="mt-2 text-xs text-fg-muted">{policy.note}</p>
        </>
      )}
    </Card>
  );
}

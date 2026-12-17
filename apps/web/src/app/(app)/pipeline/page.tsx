"use client";

import { useCallback, useEffect, useState } from "react";

import { Alert, Button, Card, Spinner } from "@/components/ui";
import { api, ApiError, type Company, type Member, type PipelineEvent, type PipelineItem, type PipelinePage, type PipelineStatus, type WorkspaceReport } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const ORDER: PipelineStatus[] = ["new", "researching", "qualified", "contacted", "opportunity", "won", "lost", "disqualified"];
const LABEL: Record<PipelineStatus, string> = { new: "New", researching: "Researching", qualified: "Qualified", disqualified: "Disqualified", contacted: "Contacted", opportunity: "Opportunity", won: "Won", lost: "Lost" };

export default function PipelinePage() {
  const { can, state } = useAuth();
  const canEdit = can("manage_pipeline");
  const [data, setData] = useState<PipelinePage | null>(null);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [owners, setOwners] = useState<Member[]>([]);
  const [report, setReport] = useState<WorkspaceReport | null>(null);
  const [view, setView] = useState<"board" | "list">("board");
  const [filter, setFilter] = useState({ status: "", overdue: false });
  const [open, setOpen] = useState<PipelineItem | null>(null);
  const [history, setHistory] = useState<PipelineEvent[]>([]);
  const [draft, setDraft] = useState({ next_action: "", follow_up_on: "", notes: "", outcome: "" });
  const [add, setAdd] = useState({ company: "", status: "new" as PipelineStatus });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const q = new URLSearchParams({ page_size: "200" });
    if (filter.status) q.set("status", filter.status);
    if (filter.overdue) q.set("overdue", "true");
    setData(await api<PipelinePage>(`/pipeline?${q}`));
    setReport(await api<WorkspaceReport>("/pipeline/report/summary"));
  }, [filter]);
  useEffect(() => { load().catch(() => setError("Could not load the pipeline.")); }, [load]);
  useEffect(() => {
    api<Company[]>("/prospecting/companies").then(setCompanies).catch(() => undefined);
    if (can("manage_members")) api<Member[]>("/members").then((m) => setOwners(m.filter((x) => x.status === "active"))).catch(() => undefined);
  }, [can]);

  const fail = (e: unknown, fb: string) => setError(e instanceof ApiError ? e.message : fb);
  const show = async (i: PipelineItem) => {
    setOpen(i); setDraft({ next_action: i.next_action ?? "", follow_up_on: i.follow_up_on ?? "", notes: i.notes ?? "", outcome: i.outcome ?? "" });
    setHistory(await api<PipelineEvent[]>(`/pipeline/${i.id}/history`).catch(() => []));
  };
  async function patch(i: PipelineItem, body: Record<string, unknown>) {
    setBusy(true); setError(null);
    try { const u = await api<PipelineItem>(`/pipeline/${i.id}`, { method: "PATCH", json: body }); await load(); if (open?.id === i.id) await show(u); }
    catch (e) { fail(e, "Could not save that."); } finally { setBusy(false); }
  }
  async function create() {
    setBusy(true); setError(null);
    try { await api("/pipeline", { method: "POST", json: { company_id: add.company, status: add.status } }); setAdd({ ...add, company: "" }); await load(); }
    catch (e) { fail(e, "Could not add that."); } finally { setBusy(false); }
  }

  if (!data) return error ? <Alert>{error}</Alert> : <Spinner />;
  const sel = "min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm";
  const card = (i: PipelineItem) => (
    <li key={i.id}>
      <button onClick={() => show(i)} className={`w-full rounded-lg border bg-surface p-2 text-left text-sm ${open?.id === i.id ? "border-accent" : "border-border"}`}>
        <div className="font-medium">{i.company_name}</div>
        {i.contact_name && <div className="text-xs text-fg-muted">{i.contact_name}</div>}
        {i.next_action && <div className="mt-1 text-xs">Next: {i.next_action}</div>}
        <div className="mt-1 text-xs text-fg-muted">{i.owner_email ?? "No owner"}{i.follow_up_on ? ` · follow up ${i.follow_up_on}` : ""}{i.overdue ? " · overdue" : ""}</div>
      </button>
    </li>
  );
  const me = state.status === "authenticated" ? state.me : null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Pipeline{me ? ` · ${me.workspace.name}` : ""}</h1>
        <p className="mt-1 max-w-2xl text-sm text-fg-muted">
          A light way to track prospects after you act on a recommendation. Follow-up dates are reminders you set yourself. “Contacted” is something you record by hand after acting outside ProspectOS. It is not proof that anything was sent.
        </p>
      </div>
      {error && <Alert>{error}</Alert>}
      {report && (
        <Card title="Summary for this workspace">
          <p className="text-sm text-fg-muted">{report.records.companies} companies · {report.records.people} people · {report.records.assessments} assessments · {report.records.drafts} drafts ({report.records.drafts_approved} approved)</p>
          <p className="mt-1 text-sm">{ORDER.map((s) => `${LABEL[s]} ${report.pipeline[s]}`).join(" · ")}</p>
        </Card>
      )}
      {canEdit && (
        <div className="flex flex-wrap items-center gap-2">
          <select aria-label="Company to add" className={sel} value={add.company} onChange={(e) => setAdd({ ...add, company: e.target.value })}>
            <option value="">Add a company…</option>{companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <select aria-label="Starting status" className={sel} value={add.status} onChange={(e) => setAdd({ ...add, status: e.target.value as PipelineStatus })}>
            {ORDER.map((s) => <option key={s} value={s}>{LABEL[s]}</option>)}
          </select>
          <Button disabled={busy || !add.company} onClick={create}>Add to pipeline</Button>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <Button variant={view === "board" ? "primary" : "secondary"} onClick={() => setView("board")}>Board</Button>
        <Button variant={view === "list" ? "primary" : "secondary"} onClick={() => setView("list")}>List</Button>
        <select aria-label="Status filter" className={sel} value={filter.status} onChange={(e) => setFilter({ ...filter, status: e.target.value })}>
          <option value="">All statuses</option>{ORDER.map((s) => <option key={s} value={s}>{LABEL[s]}</option>)}
        </select>
        <label className="flex items-center gap-1"><input type="checkbox" checked={filter.overdue} onChange={(e) => setFilter({ ...filter, overdue: e.target.checked })} /> Overdue follow-ups only</label>
        <span className="text-fg-muted">{data.total} item{data.total === 1 ? "" : "s"}</span>
      </div>
      {data.total === 0 && <p className="text-sm text-fg-muted">Nothing here yet. Accepting an opportunity report adds the company automatically.</p>}
      {view === "board" ? (
        <div className="grid gap-3 overflow-x-auto md:grid-cols-4 xl:grid-cols-8">
          {ORDER.map((s) => (
            <div key={s} className="min-w-40">
              <h2 className="mb-2 text-xs font-medium uppercase tracking-wide text-fg-muted">{LABEL[s]} ({data.items.filter((i) => i.status === s).length})</h2>
              <ul className="space-y-2">{data.items.filter((i) => i.status === s).map(card)}</ul>
            </div>
          ))}
        </div>
      ) : (
        <ul className="space-y-2">{data.items.map(card)}</ul>
      )}
      {open && (
        <Card title={open.company_name}>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <label htmlFor="pst">Status</label>
            <select id="pst" disabled={!canEdit || busy} className={sel} value={open.status} onChange={(e) => patch(open, { status: e.target.value })}>
              {ORDER.map((s) => <option key={s} value={s}>{LABEL[s]}</option>)}
            </select>
            {owners.length > 0 && (
              <>
                <label htmlFor="pow">Owner</label>
                <select id="pow" disabled={!canEdit || busy} className={sel} value={open.owner_user_id ?? ""} onChange={(e) => patch(open, { owner_user_id: e.target.value || null })}>
                  <option value="">Unassigned</option>{owners.map((o) => <option key={o.user_id} value={o.user_id}>{o.full_name}</option>)}
                </select>
              </>
            )}
            {open.contacted_at && <span className="text-xs text-fg-muted">Recorded as contacted {new Date(open.contacted_at).toLocaleDateString()} (by hand)</span>}
          </div>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <input aria-label="Next action" disabled={!canEdit} maxLength={300} placeholder="Next action" className={sel} value={draft.next_action} onChange={(e) => setDraft({ ...draft, next_action: e.target.value })} />
            <input aria-label="Follow-up date" type="date" disabled={!canEdit} className={sel} value={draft.follow_up_on} onChange={(e) => setDraft({ ...draft, follow_up_on: e.target.value })} />
          </div>
          <textarea aria-label="Notes" disabled={!canEdit} rows={3} placeholder="Notes" className="mt-3 w-full rounded-lg border border-border-strong bg-surface p-2 text-sm" value={draft.notes} onChange={(e) => setDraft({ ...draft, notes: e.target.value })} />
          {(open.status === "won" || open.status === "lost") && (
            <textarea aria-label="Outcome" disabled={!canEdit} rows={2} placeholder="Optional outcome note" className="mt-3 w-full rounded-lg border border-border-strong bg-surface p-2 text-sm" value={draft.outcome} onChange={(e) => setDraft({ ...draft, outcome: e.target.value })} />
          )}
          {canEdit && <div className="mt-3"><Button disabled={busy} onClick={() => patch(open, { next_action: draft.next_action, follow_up_on: draft.follow_up_on || null, notes: draft.notes, outcome: draft.outcome })}>Save</Button></div>}
          <h3 className="mt-4 text-sm font-medium">History</h3>
          <ul className="mt-1 space-y-1 text-xs text-fg-muted">
            {history.map((h) => <li key={h.id}>{new Date(h.created_at).toLocaleString()} · {h.summary}{h.user_email ? ` · ${h.user_email}` : ""}</li>)}
          </ul>
        </Card>
      )}
    </div>
  );
}

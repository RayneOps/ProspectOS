"use client";

import { useCallback, useEffect, useState } from "react";

import { Alert, Button, Card, Spinner } from "@/components/ui";
import { api, ApiError, type Company, type DraftPage, type OutreachDraft, type PeoplePage, type ResearchRun, type Template } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const STATUS: Record<string, string> = { draft: "In review", approved: "Approved", rejected: "Rejected" };
const CHANNEL: Record<string, string> = { email: "Email", linkedin: "LinkedIn", whatsapp: "WhatsApp" };

export default function DraftsPage() {
  const { can } = useAuth();
  const canEdit = can("manage_outreach");
  const [data, setData] = useState<DraftPage | null>(null);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [people, setPeople] = useState<PeoplePage["items"]>([]);
  const [form, setForm] = useState({ company: "", person: "", channel: "email", tone: "professional", instruction: "", template: "" });
  const [templates, setTemplates] = useState<Template[]>([]);
  const [newT, setNewT] = useState({ name: "", guidance: "" });
  const [open, setOpen] = useState<OutreachDraft | null>(null);
  const [edit, setEdit] = useState({ subject: "", body: "" });
  const [filter, setFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [working, setWorking] = useState(false);

  const load = useCallback(async () => {
    const q = new URLSearchParams({ page_size: "50" });
    if (filter) q.set("status", filter);
    setData(await api<DraftPage>(`/outreach/drafts?${q}`));
  }, [filter]);
  useEffect(() => { load().catch(() => setError("Could not load drafts.")); }, [load]);
  const loadTemplates = useCallback(() => api<Template[]>("/outreach/templates").then(setTemplates).catch(() => undefined), []);
  useEffect(() => { api<Company[]>("/prospecting/companies").then(setCompanies).catch(() => undefined); loadTemplates(); }, [loadTemplates]);
  useEffect(() => {
    setPeople([]);
    if (form.company) api<PeoplePage>(`/people?company_id=${form.company}&page_size=100`).then((p) => setPeople(p.items.filter((x) => !x.suppressed))).catch(() => undefined);
  }, [form.company]);

  const fail = (e: unknown, fallback: string) => setError(e instanceof ApiError ? e.message : fallback);
  const show = (d: OutreachDraft) => { setOpen(d); setEdit({ subject: d.subject ?? "", body: d.body }); };

  async function create() {
    setBusy(true); setWorking(true); setError(null); setNotice(null);
    try {
      let r = await api<ResearchRun>("/outreach/drafts", { method: "POST", json: { company_id: form.company, contact_id: form.person || null, channel: form.channel, tone: form.tone, instruction: form.instruction.trim() || null, template_id: form.template || null } });
      while (r.status === "queued" || r.status === "running") { await new Promise((res) => setTimeout(res, 3000)); r = await api<ResearchRun>(`/research/runs/${r.id}`); }
      if (r.status === "succeeded") { setNotice(r.summary ?? "Draft ready."); await load(); } else setError(r.error ?? "The draft could not be written.");
    } catch (e) { fail(e, "Could not start the draft."); } finally { setBusy(false); setWorking(false); }
  }
  async function save() {
    if (!open) return;
    setBusy(true); setError(null);
    try { const d = await api<OutreachDraft>(`/outreach/drafts/${open.id}`, { method: "PATCH", json: { subject: open.channel === "email" ? edit.subject : null, body: edit.body } }); show(d); setNotice("Saved."); await load(); }
    catch (e) { fail(e, "Could not save."); } finally { setBusy(false); }
  }
  async function decide(decision: "approved" | "rejected" | "draft") {
    if (!open) return;
    setBusy(true); setError(null);
    try { const d = await api<OutreachDraft>(`/outreach/drafts/${open.id}/decision`, { method: "POST", json: { decision } }); show(d); await load(); }
    catch (e) { fail(e, "Could not record that."); } finally { setBusy(false); }
  }
  async function requestReview() {
    if (!open) return;
    const message = window.prompt("Add a note for the reviewer (optional)") ?? null;
    setBusy(true); setError(null);
    try { await api("/approvals", { method: "POST", json: { target_type: "draft", target_id: open.id, message } }); setNotice("Review requested. It appears under Reviews."); }
    catch (e) { fail(e, "Could not request a review."); } finally { setBusy(false); }
  }
  async function remove() {
    if (!open || !window.confirm("Delete this draft?")) return;
    setBusy(true);
    try { await api(`/outreach/drafts/${open.id}`, { method: "DELETE" }); setOpen(null); await load(); } catch (e) { fail(e, "Could not delete."); } finally { setBusy(false); }
  }

  if (!data) return error ? <Alert>{error}</Alert> : <Spinner />;
  const sel = "min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm";
  const dirty = open ? edit.body !== open.body || (open.channel === "email" && edit.subject !== (open.subject ?? "")) : false;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Drafts</h1>
        <p className="mt-1 max-w-2xl text-sm text-fg-muted">
          Editable first-contact messages built from your business profile and the quoted evidence in a company’s opportunity report. ProspectOS never sends them: you review, edit and approve, then use the message yourself.
        </p>
      </div>
      {error && <Alert>{error}</Alert>}
      {notice && <Alert tone="info">{notice}</Alert>}
      {canEdit && (
        <Card title="Write a draft">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <select aria-label="Company" className={sel} value={form.company} onChange={(e) => setForm({ ...form, company: e.target.value, person: "" })}>
              <option value="">Choose a company</option>{companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <select aria-label="Person" className={sel} value={form.person} onChange={(e) => setForm({ ...form, person: e.target.value })}>
              <option value="">No named person</option>{people.map((p) => <option key={p.id} value={p.id}>{p.full_name}{p.title ? `, ${p.title}` : ""}</option>)}
            </select>
            <select aria-label="Channel" className={sel} value={form.channel} onChange={(e) => setForm({ ...form, channel: e.target.value })}>
              {Object.entries(CHANNEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <select aria-label="Tone" className={sel} value={form.tone} onChange={(e) => setForm({ ...form, tone: e.target.value })}>
              <option value="professional">Professional</option><option value="warm">Warm</option><option value="direct">Direct</option>
            </select>
          </div>
          <select aria-label="Template" className={`${sel} mt-3`} value={form.template} onChange={(e) => setForm({ ...form, template: e.target.value })}>
            <option value="">No template</option>{templates.filter((t) => t.channel === form.channel).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
          <input aria-label="Extra instruction" maxLength={500} placeholder="Optional instruction, for example: keep it to three sentences" className={`${sel} mt-3 w-full`} value={form.instruction} onChange={(e) => setForm({ ...form, instruction: e.target.value })} />
          <div className="mt-3 flex items-center gap-3">
            <Button disabled={busy || !form.company} onClick={create}>{working ? "Writing…" : "Write draft"}</Button>
            {working && <span className="text-sm text-fg-muted">This usually takes a minute or two.</span>}
          </div>
          <p className="mt-2 text-xs text-fg-muted">Counts toward your daily AI limit. A company with no assessment gets a general message with no company-specific claims.</p>
        </Card>
      )}
      {canEdit && (
        <Card title="Templates">
          <p className="text-sm text-fg-muted">A template is guidance on structure and tone, for example “three sentences, one question, no pricing”. Keep facts about companies out of it. Drafts take those from evidence.</p>
          <ul className="mt-2 space-y-1 text-sm">{templates.map((t) => (
            <li key={t.id} className="flex items-center justify-between gap-3"><span><strong className="font-medium">{t.name}</strong> <span className="text-xs text-fg-muted">({CHANNEL[t.channel]}) {t.guidance.slice(0, 90)}</span></span>
              <Button variant="ghost" onClick={() => api(`/outreach/templates/${t.id}`, { method: "DELETE" }).then(loadTemplates).catch(() => setError("Could not delete."))}>Delete</Button></li>))}</ul>
          <div className="mt-3 grid gap-2 sm:grid-cols-[1fr_2fr_auto]">
            <input aria-label="Template name" placeholder="Name" maxLength={160} className={sel} value={newT.name} onChange={(e) => setNewT({ ...newT, name: e.target.value })} />
            <input aria-label="Template guidance" placeholder="Guidance" maxLength={1500} className={sel} value={newT.guidance} onChange={(e) => setNewT({ ...newT, guidance: e.target.value })} />
            <Button variant="secondary" disabled={newT.name.trim().length < 2 || newT.guidance.trim().length < 10}
              onClick={() => api("/outreach/templates", { method: "POST", json: { name: newT.name, channel: form.channel, guidance: newT.guidance } }).then(() => { setNewT({ name: "", guidance: "" }); loadTemplates(); }).catch((e) => fail(e, "Could not save the template."))}>Add for {CHANNEL[form.channel]}</Button>
          </div>
        </Card>
      )}
      <div className="flex items-center gap-2">
        <label className="text-sm text-fg-muted" htmlFor="st">Show</label>
        <select id="st" className={sel} value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="">All</option><option value="draft">In review</option><option value="approved">Approved</option><option value="rejected">Rejected</option>
        </select>
        <span className="text-sm text-fg-muted">{data.total} draft{data.total === 1 ? "" : "s"}</span>
      </div>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <ul className="space-y-2">
          {data.items.length === 0 && <li className="text-sm text-fg-muted">No drafts yet.</li>}
          {data.items.map((d) => (
            <li key={d.id}>
              <button onClick={() => show(d)} className={`w-full rounded-lg border p-3 text-left text-sm ${open?.id === d.id ? "border-accent" : "border-border"}`}>
                <div className="font-medium">{d.company_name}{d.contact_name ? ` · ${d.contact_name}` : ""}</div>
                <div className="text-xs text-fg-muted">{CHANNEL[d.channel]} · {STATUS[d.status]}{d.edited ? " · edited" : ""}</div>
                <div className="mt-1 line-clamp-2 text-fg-muted">{d.subject ?? d.body}</div>
              </button>
            </li>
          ))}
        </ul>
        {open ? (
          <Card title={`${CHANNEL[open.channel]} draft · ${STATUS[open.status]}`}>
            <p className="text-sm text-fg-muted">{open.company_name}{open.contact_name ? ` · ${open.contact_name}${open.contact_title ? `, ${open.contact_title}` : ""}` : ""}</p>
            {open.channel === "email" && (
              <input aria-label="Subject" disabled={!canEdit} className={`${sel} mt-3 w-full`} value={edit.subject} maxLength={300} onChange={(e) => setEdit({ ...edit, subject: e.target.value })} />
            )}
            <textarea aria-label="Message" disabled={!canEdit} rows={12} className="mt-3 w-full rounded-lg border border-border-strong bg-surface p-3 text-sm" value={edit.body} onChange={(e) => setEdit({ ...edit, body: e.target.value })} />
            <p className="text-xs text-fg-muted">{edit.body.length} characters</p>
            {open.warnings.length > 0 && <div className="mt-3 space-y-1">{open.warnings.map((w, i) => <Alert key={i} tone="warn">{w}</Alert>)}</div>}
            <h3 className="mt-4 text-sm font-medium">Why this message says what it says</h3>
            {open.basis.length === 0 ? <p className="text-sm text-fg-muted">Nothing company-specific. The message uses only your business profile.</p> : (
              <ul className="mt-1 space-y-2 text-sm">
                {open.basis.map((b, i) => (
                  <li key={i} className="rounded-lg border border-border p-2">
                    <div>{b.statement}{b.date ? ` (${b.date})` : ""}</div>
                    {b.evidence && <blockquote className="mt-1 border-l-2 border-border pl-2 text-fg-muted">“{b.evidence}”</blockquote>}
                    {b.url && <a className="text-xs text-accent underline" href={b.url} target="_blank" rel="noreferrer noopener">{b.url}</a>}
                  </li>
                ))}
              </ul>
            )}
            {open.versions.length > 0 && <p className="mt-3 text-xs text-fg-muted">{open.versions.length} earlier version{open.versions.length === 1 ? "" : "s"} kept.</p>}
            {canEdit && (
              <div className="mt-4 flex flex-wrap gap-2">
                <Button variant="secondary" disabled={busy || !dirty} onClick={save}>Save changes</Button>
                <Button disabled={busy || dirty || open.status === "approved"} onClick={() => decide("approved")}>Approve</Button>
                <Button variant="secondary" disabled={busy || dirty || open.status === "rejected"} onClick={() => decide("rejected")}>Reject</Button>
                <Button variant="secondary" disabled={busy || dirty || open.status === "approved"} onClick={requestReview}>Ask for a review</Button>
                <Button variant="ghost" disabled={busy} onClick={remove}>Delete</Button>
              </div>
            )}
            {open.status === "approved" && <p className="mt-2 text-xs text-fg-muted">Approved means ready for you to use. ProspectOS does not send it.</p>}
          </Card>
        ) : <p className="text-sm text-fg-muted">Choose a draft to read, edit and approve it.</p>}
      </div>
    </div>
  );
}

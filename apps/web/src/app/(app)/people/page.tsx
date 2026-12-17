"use client";

import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from "react";

import { Alert, Button, Card, Spinner } from "@/components/ui";
import {
  api, ApiError, type Company, type CsvPreview, type EmailState, type Icp, type PeoplePage, type Person, type ResearchRun,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { BulkFind, NotesEditor } from "./notes-editor";

const EMAIL_LABEL: Record<EmailState, { label: string; help: string }> = {
  verified: { label: "Verified by provider", help: "A provider reported this address as deliverable." },
  publicly_listed: { label: "Publicly listed", help: "Shown on the company's own website. Not independently checked." },
  provider_unverified: { label: "From a provider, unverified", help: "A data provider supplied it. Not checked by ProspectOS." },
  inferred: { label: "Inferred", help: "Worked out, not seen anywhere." },
  unknown: { label: "Not verified", help: "From your own file or entry. Nothing has confirmed it." },
  conflicting: { label: "Sources disagree", help: "Two sources gave different addresses. Review the conflict." },
  outdated: { label: "May be out of date", help: "Last seen more than 180 days ago." },
};
const RELEVANCE_LABEL = { strong: "Strong role match", partial: "Partial role match", weak: "Weak role match", unclear: "Role unclear" } as const;
const SENIORITY = ["owner", "c_level", "vp", "head", "director", "manager"];
const FUNCTIONS = ["sales", "marketing", "finance", "operations", "technology", "people", "product", "customer", "legal", "general"];
const MAPPING_LABEL: Record<string, string> = {
  full_name: "Full name", first_name: "First name", last_name: "Last name", title: "Job title", email: "Email",
  linkedin_url: "LinkedIn address", company: "Company name", website: "Company website",
};
const MAX_CSV_BYTES = 500_000;

export default function PeoplePage() {
  const { can } = useAuth();
  const canEdit = can("manage_prospecting");
  const [companies, setCompanies] = useState<Company[]>([]);
  const [icps, setIcps] = useState<Icp[]>([]);
  const [data, setData] = useState<PeoplePage | null>(null);
  const [filters, setFilters] = useState({ company: "", q: "", relevance: "", email: "", seniority: "", fn: "", icp: "", roles: "", suppressed: false });
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [working, setWorking] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [csv, setCsv] = useState<{ text: string; preview: CsvPreview; mapping: Record<string, string>; company: string } | null>(null);

  const load = useCallback(async () => {
    const p = new URLSearchParams({ page: String(page), page_size: "25" });
    if (filters.company) p.set("company_id", filters.company);
    if (filters.q.trim()) p.set("q", filters.q.trim());
    if (filters.relevance) p.set("relevance", filters.relevance);
    if (filters.email) p.set("email_state", filters.email);
    if (filters.seniority) p.set("seniority", filters.seniority);
    if (filters.fn) p.set("function", filters.fn);
    if (filters.icp) p.set("icp_id", filters.icp);
    if (filters.roles.trim()) p.set("target_roles", filters.roles.trim());
    if (filters.suppressed) p.set("include_suppressed", "true");
    setData(await api<PeoplePage>(`/people?${p}`));
  }, [filters, page]);

  useEffect(() => {
    Promise.all([api<Company[]>("/prospecting/companies"), api<Icp[]>("/icps")]).then(([c, i]) => { setCompanies(c); setIcps(i); }).catch(() => setError("Could not load your companies."));
  }, []);
  useEffect(() => { load().catch(() => setError("Could not load people.")); }, [load]);

  const fail = (e: unknown, fallback: string) => setError(e instanceof ApiError ? e.message : fallback);
  const set = (k: keyof typeof filters, v: string | boolean) => { setFilters((f) => ({ ...f, [k]: v })); setPage(1); };

  async function findPeople() {
    if (!filters.company) { setError("Choose a company first."); return; }
    setBusy(true); setError(null); setNotice(null);
    try {
      let r = await api<ResearchRun>("/people/discover", { method: "POST", json: { company_id: filters.company } });
      setWorking("Reading the company's public pages for named people. This can take a minute or two.");
      while (r.status === "queued" || r.status === "running") {
        await new Promise((res) => setTimeout(res, 3000));
        r = await api<ResearchRun>(`/research/runs/${r.id}`);
      }
      if (r.status === "succeeded") setNotice(r.summary ?? "Finished."); else setError(r.error ?? "That run did not finish.");
      await load();
    } catch (e) { fail(e, "Could not start the search."); } finally { setBusy(false); setWorking(null); }
  }

  async function chooseCsv(e: ChangeEvent<HTMLInputElement>) {
    const input = e.currentTarget; const file = input.files?.[0]; input.value = "";
    if (!file) return;
    if (file.size > MAX_CSV_BYTES) { setError("That file is larger than 500 KB. Split it into smaller files."); return; }
    setError(null);
    try {
      const text = await file.text();
      const preview = await api<CsvPreview>("/people/import-csv/preview", { method: "POST", json: { csv_text: text } });
      setCsv({ text, preview, mapping: preview.suggested_mapping, company: filters.company });
    } catch (err) { fail(err, "Could not read that file."); }
  }

  async function importCsv() {
    if (!csv) return;
    setBusy(true); setError(null);
    try {
      const r = await api<{ created: number; existing: number; conflict: number; enriched: number; suppressed: number; problem_count: number; problems: { row: number; reason: string }[] }>(
        "/people/import-csv", { method: "POST", json: { csv_text: csv.text, mapping: csv.mapping, company_id: csv.company || null } });
      const bits = [`${r.created} added`];
      if (r.existing) bits.push(`${r.existing} already known`);
      if (r.enriched) bits.push(`${r.enriched} updated with new details`);
      if (r.conflict) bits.push(`${r.conflict} with conflicting details to review`);
      if (r.suppressed) bits.push(`${r.suppressed} skipped (do-not-contact)`);
      if (r.problem_count) bits.push(`${r.problem_count} skipped (${r.problems.slice(0, 3).map((x) => `row ${x.row}: ${x.reason}`).join("; ")}${r.problem_count > 3 ? "; …" : ""})`);
      setNotice(bits.join(", ") + "."); setCsv(null); await load();
    } catch (err) { fail(err, "Could not import that file."); } finally { setBusy(false); }
  }

  async function act(fn: () => Promise<unknown>, failMsg: string) {
    setBusy(true); setError(null);
    try { await fn(); await load(); } catch (e) { fail(e, failMsg); } finally { setBusy(false); }
  }

  if (!data) return error ? <Alert>{error}</Alert> : <Spinner />;
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  const sel = "min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">People</h1>
        <p className="mt-1 max-w-2xl text-sm text-fg-muted">
          Decision-makers at your companies. A person appears here only with a quote from the company&apos;s own page or from a file you imported. Email addresses are never guessed, and each one shows how much can be trusted.
        </p>
      </div>
      {error && <Alert>{error}</Alert>}
      {notice && <Alert tone="info">{notice}</Alert>}
      {working && <Alert tone="info">{working}</Alert>}

      {canEdit && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Find people on a company's website">
            <p className="text-sm text-fg-muted">Reads the home page and up to three team or about pages, where robots.txt allows. Choose the company in the filters below.</p>
            <div className="mt-3"><Button onClick={findPeople} disabled={busy || !filters.company}>Find people</Button></div>
          </Card>
          <Card title="Import a CSV of contacts">
            <p className="text-sm text-fg-muted">You will see how the columns are read before anything is saved.</p>
            <input type="file" accept=".csv,text/csv" onChange={chooseCsv} disabled={busy} aria-label="Choose a CSV file" className="mt-3 block text-sm" />
          </Card>
        </div>
      )}

      {csv && (
        <Card title={`Check the columns (${csv.preview.row_count} rows)`}>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {csv.preview.fields.map((f) => (
              <div key={f}>
                <label htmlFor={`m-${f}`} className="block text-sm font-medium">{MAPPING_LABEL[f] ?? f}</label>
                <select id={`m-${f}`} value={csv.mapping[f] ?? ""} className={`mt-1.5 block w-full ${sel}`}
                  onChange={(e) => setCsv((c) => { if (!c) return c; const m = { ...c.mapping }; if (e.target.value) m[f] = e.target.value; else delete m[f]; return { ...c, mapping: m }; })}>
                  <option value="">Not in the file</option>
                  {csv.preview.headers.map((h) => <option key={h} value={h}>{h}</option>)}
                </select>
              </div>
            ))}
          </div>
          <div className="mt-3">
            <label htmlFor="m-company" className="block text-sm font-medium">All rows belong to (leave empty to match by the company column)</label>
            <select id="m-company" value={csv.company} onChange={(e) => setCsv({ ...csv, company: e.target.value })} className={`mt-1.5 ${sel}`}>
              <option value="">Match by file</option>
              {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead><tr>{csv.preview.headers.map((h) => <th key={h} className="pr-4 pb-1 font-medium">{h}</th>)}</tr></thead>
              <tbody>{csv.preview.sample.map((r, i) => <tr key={i}>{csv.preview.headers.map((h) => <td key={h} className="pr-4 text-fg-muted">{r[h]}</td>)}</tr>)}</tbody>
            </table>
          </div>
          <div className="mt-4 flex gap-3">
            <Button onClick={importCsv} disabled={busy}>Import {csv.preview.row_count} rows</Button>
            <Button variant="ghost" onClick={() => setCsv(null)}>Cancel</Button>
          </div>
        </Card>
      )}

      <Card title="Filters">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <select aria-label="Company" value={filters.company} onChange={(e) => set("company", e.target.value)} className={sel}>
            <option value="">All companies</option>{companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <input aria-label="Search people" placeholder="Search name, title or email" value={filters.q} onChange={(e) => set("q", e.target.value)} className={sel} />
          <select aria-label="Seniority" value={filters.seniority} onChange={(e) => set("seniority", e.target.value)} className={sel}>
            <option value="">Any seniority</option>{SENIORITY.map((s) => <option key={s} value={s}>{s.replace("_", "-")}</option>)}
          </select>
          <select aria-label="Function" value={filters.fn} onChange={(e) => set("fn", e.target.value)} className={sel}>
            <option value="">Any function</option>{FUNCTIONS.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select aria-label="Target roles from ICP" value={filters.icp} onChange={(e) => set("icp", e.target.value)} className={sel}>
            <option value="">Target roles: none</option>{icps.map((i) => <option key={i.id} value={i.id}>Roles from ICP: {i.name}</option>)}
          </select>
          <input aria-label="Target roles" placeholder="Or type roles, comma separated" value={filters.roles} onChange={(e) => set("roles", e.target.value)} className={sel} />
          <select aria-label="Role match" value={filters.relevance} onChange={(e) => set("relevance", e.target.value)} className={sel}>
            <option value="">Any role match</option>{Object.entries(RELEVANCE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <select aria-label="Email state" value={filters.email} onChange={(e) => set("email", e.target.value)} className={sel}>
            <option value="">Any email state</option>{Object.entries(EMAIL_LABEL).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select>
        </div>
        <BulkFind companies={companies} canEdit={canEdit} />
        <label className="mt-3 flex items-center gap-2 text-sm"><input type="checkbox" checked={filters.suppressed} onChange={(e) => set("suppressed", e.target.checked)} /> Show people on the do-not-contact list</label>
        <p className="mt-2 text-xs text-fg-subtle">Role match is judged from the title against the roles you give; it says nothing about whether the company is a good fit.</p>
      </Card>

      {data.items.length === 0 ? <Card><p className="text-sm text-fg-muted">No people match. Choose a company and find people on its website, or import a CSV.</p></Card> : (
        <ul className="space-y-3">
          {data.items.map((p) => (
            <li key={p.id}>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold">{p.full_name}
                      {p.role_relevance && <span className="ml-2 rounded-full border border-border px-2 py-0.5 text-xs font-normal">{RELEVANCE_LABEL[p.role_relevance]}</span>}
                      {p.suppressed && <span className="ml-2 rounded-full bg-warn-soft px-2 py-0.5 text-xs font-normal text-warn">Do not contact</span>}
                      {p.conflicts.length > 0 && <span className="ml-2 rounded-full bg-warn-soft px-2 py-0.5 text-xs font-normal text-warn">{p.conflicts.length} conflict(s)</span>}
                    </p>
                    <p className="text-sm text-fg-muted">{p.title ?? "Title not known"} · {p.company_name}{p.seniority && ` · ${p.seniority.replace("_", "-")}`}{p.function && ` · ${p.function}`}</p>
                    <p className="mt-1 text-sm">
                      {p.email ? <>{p.email} <span className="ml-1 rounded bg-accent-soft px-1.5 py-0.5 text-xs text-accent-hover" title={EMAIL_LABEL[p.email_state].help}>{EMAIL_LABEL[p.email_state].label}</span>{p.is_generic_address && <span className="ml-1 text-xs text-fg-subtle">shared address</span>}</> : <span className="text-fg-subtle">No email known</span>}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <Button variant="secondary" onClick={() => setOpen(open === p.id ? null : p.id)} aria-expanded={open === p.id}>{open === p.id ? "Hide details" : "Details"}</Button>
                  </div>
                </div>
                {open === p.id && (
                  <div className="mt-4 space-y-3 border-t border-border pt-4 text-sm">
                    {p.role_relevance_reason && <p><span className="font-medium">Role match: </span>{p.role_relevance_reason}</p>}
                    <div>
                      <p className="font-medium">Works at {p.company_name}, because</p>
                      {p.association.length === 0 ? <p className="text-fg-muted">No evidence recorded.</p> : p.association.map((a, i) => (
                        <p key={i} className="text-fg-muted">{a.quote ? <>“{a.quote}”</> : (a.note ?? "Stated in your file")} {a.url && <a href={a.url} target="_blank" rel="noreferrer noopener" className="underline">source</a>}</p>
                      ))}
                    </div>
                    <div>
                      <p className="font-medium">Where each detail came from</p>
                      <ul className="text-fg-muted">
                        {Object.entries(p.provenance).map(([field, v]) => (
                          <li key={field}>{field.replace("_", " ")}: {v.source.replace("_", " ")}{v.inferred && " (worked out from the title, not stated)"} · {new Date(v.retrieved_at).toLocaleDateString()} {v.url && <a href={v.url} target="_blank" rel="noreferrer noopener" className="underline">source</a>}</li>
                        ))}
                      </ul>
                    </div>
                    {p.conflicts.map((c, i) => (
                      <div key={i} className="rounded-lg border border-border p-3">
                        <p className="font-medium">Sources disagree about the {c.field}</p>
                        <p className="text-fg-muted">Kept: <strong>{c.existing}</strong> · Other source ({c.source.replace("_", " ")}): <strong>{c.incoming}</strong></p>
                        {canEdit && (
                          <div className="mt-2 flex gap-2">
                            <Button variant="secondary" disabled={busy} onClick={() => act(() => api(`/people/${p.id}/conflicts/${i}/resolve`, { method: "POST", json: { choice: "existing" } }), "Could not resolve.")}>Keep current</Button>
                            <Button variant="secondary" disabled={busy} onClick={() => act(() => api(`/people/${p.id}/conflicts/${i}/resolve`, { method: "POST", json: { choice: "incoming" } }), "Could not resolve.")}>Use the other</Button>
                          </div>
                        )}
                      </div>
                    ))}
                    {canEdit && !p.suppressed && <NotesEditor person={p} onSaved={() => load().catch(() => undefined)} />}
                    {canEdit && !p.suppressed && (
                      <div className="flex flex-wrap gap-2 border-t border-border pt-3">
                        <Button variant="ghost" disabled={busy} onClick={() => act(() => api(`/people/${p.id}/suppress`, { method: "POST", json: { reason: "objection" } }), "Could not update.")}>Do not contact</Button>
                        <Button variant="ghost" disabled={busy} onClick={() => { if (window.confirm(`Erase ${p.full_name}? Their address is remembered as do-not-contact so it does not come back.`)) act(() => api(`/people/${p.id}`, { method: "DELETE" }), "Could not erase."); }}>Erase this person</Button>
                      </div>
                    )}
                  </div>
                )}
              </Card>
            </li>
          ))}
        </ul>
      )}
      {pages > 1 && (
        <div className="flex items-center justify-center gap-3 text-sm">
          <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
          <span>Page {page} of {pages} · {data.total} people</span>
          <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
        </div>
      )}
    </div>
  );
}

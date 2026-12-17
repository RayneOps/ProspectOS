"use client";

import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from "react";

import { Alert, Button, Card, Field, Spinner } from "@/components/ui";
import {
  api, apiText, ApiError, type CompanyCandidate, type CandidatePage, type DiscoveryStatus, type Icp, type ResearchRun, type SavedSearch,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";

const VERIFY_LABEL: Record<CompanyCandidate["verification_status"], string> = {
  user_provided: "From your file, not checked", website_confirmed: "Website read and checked", unconfirmed: "Not confirmed",
};
const FIT_LABEL: Record<NonNullable<CompanyCandidate["fit"]>, string> = { strong: "Strong fit", partial: "Partial fit", weak: "Weak fit", unclear: "Fit unclear" };
const TABS: { key: "new" | "saved" | "excluded" | "all"; label: string }[] = [
  { key: "new", label: "To review" }, { key: "saved", label: "Saved" }, { key: "excluded", label: "Excluded" }, { key: "all", label: "All" },
];
const MAX_CSV_BYTES = 500_000;

export default function DiscoveryPage() {
  const { can } = useAuth();
  const canEdit = can("manage_prospecting");
  const [status, setStatus] = useState<DiscoveryStatus | null>(null);
  const [icps, setIcps] = useState<Icp[]>([]);
  const [searches, setSearches] = useState<SavedSearch[]>([]);
  const [data, setData] = useState<CandidatePage | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]["key"]>("new");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [working, setWorking] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);

  const loadCandidates = useCallback(async () => {
    const params = new URLSearchParams({ page: String(page), page_size: "25" });
    if (tab !== "all") params.set("state", tab);
    if (q.trim()) params.set("q", q.trim());
    setData(await api<CandidatePage>(`/discovery/candidates?${params}`));
  }, [tab, q, page]);
  const loadSearches = useCallback(async () => setSearches(await api<SavedSearch[]>("/discovery/searches")), []);

  useEffect(() => {
    Promise.all([api<DiscoveryStatus>("/discovery/status"), api<Icp[]>("/icps"), loadSearches()])
      .then(([s, i]) => { setStatus(s); setIcps(i); })
      .catch(() => setError("Could not load discovery."));
  }, [loadSearches]);
  useEffect(() => { loadCandidates().catch(() => setError("Could not load candidates.")); }, [loadCandidates]);

  const fail = (e: unknown, fallback: string) => setError(e instanceof ApiError ? e.message : fallback);

  // Reading websites takes a while, so it runs in the background; this waits for it and reports what happened.
  async function waitFor(run: ResearchRun) {
    setWorking("Reading the websites. This can take a minute or two; you can keep this page open.");
    try {
      let r = run;
      while (r.status === "queued" || r.status === "running") {
        await new Promise((res) => setTimeout(res, 3000));
        r = await api<ResearchRun>(`/research/runs/${r.id}`);
      }
      if (r.status === "succeeded") setNotice(r.summary ?? "Finished.");
      else setError(r.error ?? "That run did not finish.");
      await loadCandidates(); await loadSearches();
    } finally { setWorking(null); }
  }

  async function addUrls(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    const urls = String(f.get("urls") ?? "").split(/\s+/).map((s) => s.trim()).filter(Boolean);
    if (urls.length === 0) return;
    if (urls.length > 10) { setError("Add up to 10 websites at a time."); return; }
    setBusy(true); setError(null); setNotice(null);
    try {
      const run = await api<ResearchRun>("/discovery/candidates/from-urls", { method: "POST", json: { urls, icp_id: String(f.get("icp") ?? "") || null } });
      form.reset();
      await waitFor(run);
    } catch (err) { fail(err, "Could not start reading those websites."); } finally { setBusy(false); }
  }

  async function importCsv(e: ChangeEvent<HTMLInputElement>) {
    const input = e.currentTarget;
    const file = input.files?.[0];
    input.value = "";
    if (!file) return;
    if (file.size > MAX_CSV_BYTES) { setError("That file is larger than 500 KB. Split it into smaller files."); return; }
    setBusy(true); setError(null); setNotice(null);
    try {
      const r = await api<{ created: number; duplicates: number; already_saved: number; invalid_count: number; invalid: { row: number; reason: string }[] }>(
        "/discovery/candidates/import-csv", { method: "POST", json: { csv_text: await file.text() } });
      const bits = [`${r.created} added`];
      if (r.duplicates) bits.push(`${r.duplicates} already known`);
      if (r.already_saved) bits.push(`${r.already_saved} already saved`);
      if (r.invalid_count) bits.push(`${r.invalid_count} skipped (${r.invalid.slice(0, 3).map((x) => `row ${x.row}: ${x.reason}`).join("; ")}${r.invalid_count > 3 ? "; …" : ""})`);
      setNotice(bits.join(", ") + ". These come from your file and have not been checked.");
      setTab("new"); setPage(1); await loadCandidates();
    } catch (err) { fail(err, "Could not import that file."); } finally { setBusy(false); }
  }

  async function createSearch(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    const icp = String(f.get("icp") ?? "");
    const query = String(f.get("query") ?? "").trim();
    if (!icp && !query) { setError("Choose an ICP or describe the companies you want."); return; }
    setBusy(true); setError(null);
    try {
      await api("/discovery/searches", { method: "POST", json: {
        name: String(f.get("name") ?? "").trim(), icp_id: icp || null, criteria: query ? { query, countries: [], industries: [], keywords: [], exclusions: [] } : null } });
      form.reset(); await loadSearches(); setNotice("Search saved.");
    } catch (err) { fail(err, "Could not save the search."); } finally { setBusy(false); }
  }

  async function runSearch(id: string) {
    setBusy(true); setError(null); setNotice(null);
    try { await waitFor(await api<ResearchRun>(`/discovery/searches/${id}/run`, { method: "POST" })); }
    catch (err) { fail(err, "Could not run the search."); } finally { setBusy(false); }
  }

  async function setState(c: CompanyCandidate, state: CompanyCandidate["state"]) {
    setBusy(true); setError(null);
    try { await api(`/discovery/candidates/${c.id}`, { method: "PATCH", json: { state } }); await loadCandidates(); }
    catch (err) { fail(err, "Could not update that company."); } finally { setBusy(false); }
  }

  async function exportCsv() {
    try {
      const params = new URLSearchParams(); if (tab !== "all") params.set("state", tab);
      const url = URL.createObjectURL(new Blob([await apiText(`/discovery/candidates/export.csv?${params}`)], { type: "text/csv" }));
      const a = document.createElement("a"); a.href = url; a.download = "candidates.csv"; a.click(); URL.revokeObjectURL(url);
    } catch (err) { fail(err, "Could not export."); }
  }

  if (!status || !data) return error ? <Alert>{error}</Alert> : <Spinner />;
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Discovery</h1>
        <p className="mt-1 max-w-2xl text-sm text-fg-muted">
          Build a list of real companies. Everything here is a candidate until you review it: websites are read where their robots.txt allows, and a fact is only shown as checked when the page itself says it.
        </p>
      </div>
      {error && <Alert>{error}</Alert>}
      {notice && <Alert tone="info">{notice}</Alert>}
      {working && <Alert tone="info">{working}</Alert>}
      {status.search_note && <Alert tone="warn">{status.search_note}</Alert>}

      {canEdit && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Paste company websites">
            <form onSubmit={addUrls} className="space-y-3">
              <div>
                <label htmlFor="d-urls" className="block text-sm font-medium">Websites (up to 10, one per line)</label>
                <textarea id="d-urls" name="urls" rows={4} required className="mt-1.5 block w-full rounded-lg border border-border-strong bg-surface px-3 py-2 text-sm" />
              </div>
              <div>
                <label htmlFor="d-icp" className="block text-sm font-medium">Judge fit against an ICP (optional)</label>
                <select id="d-icp" name="icp" className="mt-1.5 block min-h-10 w-full rounded-lg border border-border-strong bg-surface px-2 text-sm">
                  <option value="">No ICP</option>
                  {icps.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
                </select>
              </div>
              <Button type="submit" disabled={busy || !!working}>Read and check</Button>
            </form>
          </Card>
          <Card title="Import a CSV">
            <p className="text-sm text-fg-muted">Needs a company name or website column; country, city, industry, size and description are used when present. Up to {status.csv_max_rows} rows.</p>
            <input type="file" accept=".csv,text/csv" onChange={importCsv} disabled={busy} aria-label="Choose a CSV file" className="mt-3 block text-sm" />
          </Card>
          <Card title="Saved searches">
            <form onSubmit={createSearch} className="space-y-3">
              <Field id="s-name" name="name" label="Name" required maxLength={200} />
              <div>
                <label htmlFor="s-icp" className="block text-sm font-medium">From an ICP</label>
                <select id="s-icp" name="icp" className="mt-1.5 block min-h-10 w-full rounded-lg border border-border-strong bg-surface px-2 text-sm">
                  <option value="">None</option>
                  {icps.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
                </select>
              </div>
              <Field id="s-query" name="query" label="Or describe the companies" maxLength={400} />
              <Button type="submit" variant="secondary" disabled={busy}>Save search</Button>
            </form>
            {searches.length > 0 && (
              <ul className="mt-4 space-y-2 border-t border-border pt-3 text-sm">
                {searches.map((s) => (
                  <li key={s.id} className="flex items-center justify-between gap-2">
                    <span className="min-w-0 truncate" title={s.criteria.query}>{s.name}{s.run_count > 0 && <span className="text-fg-subtle"> · run {s.run_count}×</span>}</span>
                    <Button variant="ghost" disabled={busy || !!working || !status.search_configured} onClick={() => runSearch(s.id)}
                      title={status.search_configured ? "Run again" : "Needs a web search provider"}>Run</Button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" aria-label="CompanyCandidate state" className="flex gap-1">
          {TABS.map((t) => (
            <button key={t.key} role="tab" aria-selected={tab === t.key} onClick={() => { setTab(t.key); setPage(1); }}
              className={`rounded-lg px-3 py-1.5 text-sm ${tab === t.key ? "bg-accent-soft font-medium text-accent-hover" : "text-fg-muted hover:text-fg"}`}>{t.label}</button>
          ))}
        </div>
        <div className="flex gap-3">
          <input aria-label="Search candidates" placeholder="Search name or domain" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }}
            className="min-h-10 rounded-lg border border-border-strong bg-surface px-3 text-sm" />
          <Button variant="secondary" onClick={exportCsv} disabled={data.total === 0}>Export CSV</Button>
        </div>
      </div>

      {data.items.length === 0 ? <Card><p className="text-sm text-fg-muted">{tab === "new" ? "Nothing to review. Paste websites or import a CSV above." : "Nothing here."}</p></Card> : (
        <ul className="space-y-3">
          {data.items.map((c) => (
            <li key={c.id}>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold">{c.name}
                      <span className="ml-2 rounded-full bg-accent-soft px-2 py-0.5 text-xs font-normal text-accent-hover">{VERIFY_LABEL[c.verification_status]}</span>
                      {c.fit && <span className="ml-2 rounded-full border border-border px-2 py-0.5 text-xs font-normal">{FIT_LABEL[c.fit]}</span>}
                    </p>
                    <p className="text-xs text-fg-subtle">
                      {c.website_url ? <a href={c.website_url} target="_blank" rel="noreferrer noopener" className="underline">{c.domain ?? c.website_url}</a> : "No website"}
                      {[c.city, c.country].filter(Boolean).length > 0 && ` · ${[c.city, c.country].filter(Boolean).join(", ")}`}
                      {c.industry && ` · ${c.industry}`}{c.employee_range && ` · ${c.employee_range} staff`}
                      {` · source: ${c.source_provider.replace("_", " ")}`}
                    </p>
                    {c.description && <p className="mt-2 text-sm text-fg-muted">{c.description}</p>}
                  </div>
                  <div className="flex gap-2">
                    <Button variant="secondary" onClick={() => setOpen(open === c.id ? null : c.id)} aria-expanded={open === c.id}>{open === c.id ? "Hide evidence" : "Evidence"}</Button>
                    {canEdit && c.state !== "saved" && <Button disabled={busy} onClick={() => setState(c, "saved")}>Save</Button>}
                    {canEdit && c.state === "new" && <Button variant="ghost" disabled={busy} onClick={() => setState(c, "excluded")}>Exclude</Button>}
                    {canEdit && c.state === "excluded" && <Button variant="ghost" disabled={busy} onClick={() => setState(c, "new")}>Restore</Button>}
                    {c.state === "saved" && <span className="self-center text-xs text-fg-subtle">Saved to Prospects</span>}
                  </div>
                </div>
                {open === c.id && (
                  <div className="mt-4 space-y-3 border-t border-border pt-4 text-sm">
                    {c.evidence.length === 0 && c.fit_reasons.length === 0 && <p className="text-fg-muted">No quotes from a website for this company. {c.verification_status === "user_provided" ? "The details come from your file." : ""}</p>}
                    {c.evidence.map((e, i) => <p key={`e${i}`}><span className="font-medium">{e.field.replace("_", " ")}: </span>{e.value} <span className="text-fg-subtle">— “{e.quote}” <a className="underline" href={e.url} target="_blank" rel="noreferrer noopener">source</a></span></p>)}
                    {c.fit_reasons.map((r, i) => <p key={`r${i}`}><span className="font-medium">Why it may fit: </span>{r.statement} <span className="text-fg-subtle">— “{r.quote}”</span></p>)}
                    {Object.keys(c.unverified).length > 0 && (
                      <p className="text-fg-muted"><span className="font-medium">Not confirmed by the page: </span>{Object.entries(c.unverified).map(([k, v]) => `${k.replace("_", " ")} “${v}”`).join("; ")}</p>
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
          <span>Page {page} of {pages} · {data.total} companies</span>
          <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
        </div>
      )}
    </div>
  );
}

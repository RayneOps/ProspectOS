"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, Spinner } from "@/components/ui";
import { api, ApiError, type Candidate, type Company, type Contact, type Icp, type Lead, type LeadList, type ProviderInfo } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function ProspectsPage() {
  const { can } = useAuth();
  const canEdit = can("manage_prospecting");
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [companies, setCompanies] = useState<Company[] | null>(null);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [lists, setLists] = useState<LeadList[]>([]);
  const [icps, setIcps] = useState<Icp[]>([]);
  const [open, setOpen] = useState<string | null>(null);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [icpId, setIcpId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const [p, c, l, ls, i] = await Promise.all([
      api<ProviderInfo[]>("/prospecting/providers"), api<Company[]>("/prospecting/companies"), api<Lead[]>("/prospecting/leads"),
      api<LeadList[]>("/prospecting/lists"), api<Icp[]>("/icps"),
    ]);
    setProviders(p); setCompanies(c); setLeads(l); setLists(ls); setIcps(i);
  }, []);
  useEffect(() => { load().catch(() => setError("Could not load prospects.")); }, [load]);

  const run = async (fn: () => Promise<unknown>, fail: string) => {
    setBusy(true); setError(null); setNotice(null);
    try { await fn(); await load(); } catch (e) { setError(e instanceof ApiError ? e.message : fail); } finally { setBusy(false); }
  };
  const form = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); return new FormData(e.currentTarget); };
  const text = (f: FormData, k: string) => String(f.get(k) ?? "").trim();

  const openCompany = (id: string) => run(async () => {
    if (open === id) return setOpen(null);
    setContacts(await api<Contact[]>(`/prospecting/contacts?company_id=${id}`)); setOpen(id);
  }, "Could not open the company.");

  const refreshContacts = async (id: string) => setContacts(await api<Contact[]>(`/prospecting/contacts?company_id=${id}`));

  if (!companies) return error ? <Alert>{error}</Alert> : <Spinner />;
  const configured = (k: string) => providers.find((p) => p.key === k)?.configured;
  const leadContactIds = new Set(leads.map((l) => l.contact.id));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Prospects</h1>
        <p className="mt-1 text-sm text-fg-muted">Every company and contact here came from you or from a named source, and shows where. ProspectOS never makes up leads.</p>
      </div>
      {error && <Alert>{error}</Alert>}
      {notice && <Alert tone="info">{notice}</Alert>}

      <Card title="Data sources">
        <ul className="grid gap-3 sm:grid-cols-2 text-sm">
          {providers.map((p) => (
            <li key={p.key} className="rounded-lg border border-border p-3">
              <p className="font-medium">{p.label} <span className={`ml-1 text-xs ${p.configured ? "text-accent-hover" : "text-warn"}`}>{p.configured ? "ready" : "not set up"}</span></p>
              <p className="text-fg-muted">{p.provides.join(", ")}</p>
              {p.reason && <p className="text-xs text-warn">{p.reason}</p>}
              {p.limitation && <p className="text-xs text-fg-subtle">{p.limitation}</p>}
            </li>
          ))}
        </ul>
      </Card>

      {canEdit && (
        <Card title="Add a company">
          <form onSubmit={(e) => { const f = form(e); const el = e.currentTarget; run(async () => {
            await api("/prospecting/companies", { method: "POST", json: { name: text(f, "name") || null, domain: text(f, "domain") || null } }); el.reset();
          }, "Could not add the company."); }} className="grid gap-4 sm:grid-cols-[2fr_2fr_auto] sm:items-end">
            <Field id="co-domain" name="domain" label="Website" placeholder="example.com" />
            <Field id="co-name" name="name" label="Name (if no website)" />
            <Button type="submit" disabled={busy}>Add</Button>
          </form>
          {configured("companies_house") && (
            <form onSubmit={(e) => { const f = form(e); run(async () => setCandidates(await api<Candidate[]>("/prospecting/companies/search", { method: "POST", json: { query: text(f, "q") } })), "Search failed."); }}
              className="mt-5 grid gap-4 border-t border-border pt-5 sm:grid-cols-[4fr_auto] sm:items-end">
              <Field id="ch-q" name="q" label="Search UK Companies House by name" minLength={2} required />
              <Button type="submit" variant="secondary" disabled={busy}>Search</Button>
            </form>
          )}
          {candidates.length > 0 && (
            <ul className="mt-4 space-y-2 text-sm">
              {candidates.map((c) => (
                <li key={c.source_ref ?? c.name} className="flex items-center justify-between gap-3 rounded-lg border border-border p-3">
                  <span><strong>{c.name}</strong> <span className="text-fg-subtle">{c.description}</span> {c.source_url && <a href={c.source_url} target="_blank" rel="noreferrer" className="text-accent underline underline-offset-4">source</a>}</span>
                  <Button variant="secondary" disabled={busy} onClick={() => run(async () => {
                    await api("/prospecting/companies", { method: "POST", json: { name: c.name, country: c.country, description: c.description, source_provider: c.source_provider, source_ref: c.source_ref, source_url: c.source_url } });
                    setCandidates((l) => l.filter((x) => x !== c));
                  }, "Could not add it.")}>Add</Button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      <Card title={`Companies (${companies.length})`}>
        {companies.length === 0 ? <p className="text-sm text-fg-muted">No companies yet.</p> : (
          <ul className="space-y-3">
            {companies.map((c) => (
              <li key={c.id} className="rounded-lg border border-border p-4 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold">{c.name}</p>
                    <p className="text-xs text-fg-subtle">{c.domain_normalized ?? "no website"} · source: {c.source_provider}{c.data_freshness_at ? ` · checked ${new Date(c.data_freshness_at).toLocaleDateString()}` : ""}</p>
                  </div>
                  <Button variant="secondary" onClick={() => openCompany(c.id)}>{open === c.id ? "Close" : "Open"}</Button>
                </div>
                {open === c.id && (
                  <div className="mt-4 space-y-4 border-t border-border pt-4">
                    {c.description && <p className="text-fg-muted">{c.description}</p>}
                    {canEdit && c.domain_normalized && (
                      <div className="flex flex-wrap gap-3">
                        <Button variant="secondary" disabled={busy} onClick={() => run(async () => {
                          const r = await api<{ contacts_added: number; contacts_existing: number }>(`/prospecting/companies/${c.id}/discover`, { method: "POST", json: { provider: "website_public" } });
                          setNotice(`Read the public website: ${r.contacts_added} new contact(s), ${r.contacts_existing} already known.`); await refreshContacts(c.id);
                        }, "Could not read the website.")}>Find public contacts</Button>
                        <Button variant="secondary" disabled={busy || !configured("hunter")} title={configured("hunter") ? undefined : "HUNTER_API_KEY is not set"} onClick={() => run(async () => {
                          const r = await api<{ contacts_added: number; contacts_existing: number }>(`/prospecting/companies/${c.id}/discover`, { method: "POST", json: { provider: "hunter" } });
                          setNotice(`Hunter: ${r.contacts_added} new contact(s), ${r.contacts_existing} already known.`); await refreshContacts(c.id);
                        }, "Hunter lookup failed.")}>Search Hunter</Button>
                      </div>
                    )}
                    {contacts.length === 0 ? <p className="text-fg-subtle">No contacts yet.</p> : (
                      <ul className="divide-y divide-border">
                        {contacts.map((p) => (
                          <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 py-2">
                            <span>
                              {p.full_name}{p.title ? `, ${p.title}` : ""} {p.raw_data.generic && <span className="rounded bg-warn-soft px-1.5 text-xs text-warn">generic address</span>}
                              <span className="block text-xs text-fg-subtle">{p.email ?? "no email"} · {p.source_provider}{p.source_url && <> · <a href={p.source_url} target="_blank" rel="noreferrer" className="underline">source</a></>}</span>
                            </span>
                            {canEdit && (leadContactIds.has(p.id) ? <span className="text-xs text-fg-subtle">Lead</span> :
                              <Button variant="secondary" disabled={busy} onClick={() => run(() => api("/prospecting/leads", { method: "POST", json: { contact_id: p.id, icp_id: icpId || null } }), "Could not add the lead.")}>Add as lead</Button>)}
                          </li>
                        ))}
                      </ul>
                    )}
                    {canEdit && (
                      <form onSubmit={(e) => { const f = form(e); const el = e.currentTarget; run(async () => {
                        await api("/prospecting/contacts", { method: "POST", json: { company_id: c.id, full_name: text(f, "full_name"), email: text(f, "email") || null, title: text(f, "title") || null } });
                        el.reset(); await refreshContacts(c.id);
                      }, "Could not add the contact."); }} className="grid gap-3 sm:grid-cols-[2fr_2fr_2fr_auto] sm:items-end">
                        <Field id={`n-${c.id}`} name="full_name" label="Name" required />
                        <Field id={`e-${c.id}`} name="email" type="email" label="Email" />
                        <Field id={`t-${c.id}`} name="title" label="Title" />
                        <Button type="submit" variant="secondary" disabled={busy}>Add contact</Button>
                      </form>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title={`Leads (${leads.length})`} action={canEdit && icps.length > 0 && (
        <label className="flex items-center gap-2 text-sm">New leads use ICP
          <select value={icpId} onChange={(e) => setIcpId(e.target.value)} className="min-h-9 rounded-lg border border-border-strong bg-surface px-2 text-sm">
            <option value="">none</option>{icps.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
          </select>
        </label>)}>
        {leads.length === 0 ? <p className="text-sm text-fg-muted">No leads yet. Open a company and add a contact as a lead.</p> : (
          <ul className="divide-y divide-border text-sm">
            {leads.map((l) => (
              <li key={l.id} className="flex items-center justify-between gap-3 py-2.5">
                <label className="flex items-center gap-3">
                  {canEdit && lists.length > 0 && <input type="checkbox" checked={picked.has(l.id)} aria-label={`Select ${l.contact.full_name}`}
                    onChange={() => setPicked((s) => { const n = new Set(s); if (n.has(l.id)) n.delete(l.id); else n.add(l.id); return n; })} />}
                  <span>{l.contact.full_name} <span className="text-fg-subtle">at {l.company.name}</span></span>
                </label>
                <span className="text-xs text-fg-subtle">{l.status} · {l.score === null ? "not scored" : `score ${l.score}`}</span>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-3 text-xs text-fg-subtle">Scoring is not built yet, so leads are shown as “not scored” rather than given a number.</p>
      </Card>

      <Card title="Lists">
        {canEdit && (
          <form onSubmit={(e) => { const f = form(e); const el = e.currentTarget; run(async () => { await api("/prospecting/lists", { method: "POST", json: { name: text(f, "name") } }); el.reset(); }, "Could not create the list."); }}
            className="mb-4 grid gap-3 sm:grid-cols-[3fr_auto] sm:items-end">
            <Field id="list-name" name="name" label="New list" required /><Button type="submit" disabled={busy}>Create</Button>
          </form>
        )}
        {lists.length === 0 ? <p className="text-sm text-fg-muted">No lists yet.</p> : (
          <ul className="space-y-2 text-sm">
            {lists.map((l) => (
              <li key={l.id} className="flex items-center justify-between gap-3">
                <span>{l.name} <span className="text-fg-subtle">· {l.member_count} lead(s)</span></span>
                {canEdit && <Button variant="secondary" disabled={busy || picked.size === 0} onClick={() => run(async () => { await api(`/prospecting/lists/${l.id}/members`, { method: "POST", json: { lead_ids: [...picked] } }); setPicked(new Set()); }, "Could not add to the list.")}>
                  Add {picked.size} selected</Button>}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

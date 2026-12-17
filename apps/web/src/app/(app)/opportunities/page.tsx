"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, Spinner } from "@/components/ui";
import {
  api, ApiError, type Company, type Icp, type Likelihood, type OpportunityDetail, type OpportunityPage, type ResearchRun,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";

const LIKELIHOOD: Record<Likelihood, { label: string; tone: string }> = {
  high: { label: "High likelihood", tone: "bg-accent-soft text-accent-hover" },
  moderate: { label: "Moderate likelihood", tone: "bg-accent-soft text-accent-hover" },
  possible: { label: "Possible, evidence insufficient", tone: "border border-border" },
  low: { label: "Low likelihood", tone: "bg-warn-soft text-warn" },
  cannot_assess: { label: "Cannot assess", tone: "border border-border" },
};
const FIT: Record<string, string> = { strong: "Strong fit", partial: "Partial fit", weak: "Weak fit", unclear: "Fit unclear", excluded: "Excluded by the ICP", gap: "No suitable contact" };
const DECISION: Record<string, string> = { open: "Not decided", accepted: "Accepted", rejected: "Rejected", research_more: "Needs more research" };
const SIGNAL_TYPES = ["hiring", "expansion", "funding", "procurement", "launch", "public_request", "leadership_change", "partnership", "other"];

function Badge({ children, tone = "border border-border" }: { children: React.ReactNode; tone?: string }) {
  return <span className={`rounded-full px-2 py-0.5 text-xs font-normal ${tone}`}>{children}</span>;
}

export default function OpportunitiesPage() {
  const { can } = useAuth();
  const canEdit = can("manage_prospecting");
  const [companies, setCompanies] = useState<Company[]>([]);
  const [icps, setIcps] = useState<Icp[]>([]);
  const [data, setData] = useState<OpportunityPage | null>(null);
  const [filter, setFilter] = useState({ likelihood: "", decision: "" });
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<OpportunityDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [working, setWorking] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [pick, setPick] = useState({ company: "", icp: "" });
  const [reason, setReason] = useState("");

  const load = useCallback(async () => {
    const p = new URLSearchParams({ page: String(page), page_size: "25" });
    if (filter.likelihood) p.set("likelihood", filter.likelihood);
    if (filter.decision) p.set("decision", filter.decision);
    setData(await api<OpportunityPage>(`/opportunities?${p}`));
  }, [filter, page]);

  useEffect(() => {
    Promise.all([api<Company[]>("/prospecting/companies"), api<Icp[]>("/icps")]).then(([c, i]) => { setCompanies(c); setIcps(i.filter((x) => x.status === "active")); }).catch(() => setError("Could not load your companies."));
  }, []);
  useEffect(() => { load().catch(() => setError("Could not load opportunities.")); }, [load]);

  const fail = (e: unknown, fallback: string) => setError(e instanceof ApiError ? e.message : fallback);

  async function assess(companyId: string, icpId: string) {
    setBusy(true); setError(null); setNotice(null);
    try {
      let r = await api<ResearchRun>("/opportunities/assess", { method: "POST", json: { company_id: companyId, icp_id: icpId } });
      setWorking("Reading the company's public pages and weighing the evidence. This usually takes one to two minutes.");
      while (r.status === "queued" || r.status === "running") {
        await new Promise((res) => setTimeout(res, 3000));
        r = await api<ResearchRun>(`/research/runs/${r.id}`);
      }
      if (r.status === "succeeded") setNotice(r.summary ?? "Assessment finished."); else setError(r.error ?? "The assessment did not finish.");
      await load();
    } catch (e) { fail(e, "Could not start the assessment."); } finally { setBusy(false); setWorking(null); }
  }

  async function openReport(id: string) {
    setError(null); setReason("");
    try { setOpen(await api<OpportunityDetail>(`/opportunities/${id}`)); } catch (e) { fail(e, "Could not open the report."); }
  }

  async function decide(decision: "accepted" | "rejected" | "research_more") {
    if (!open) return;
    setBusy(true); setError(null);
    try {
      const r = await api<{ lead_id: string | null }>(`/opportunities/${open.id}/decision`, { method: "POST", json: { decision, reason: reason.trim() || null } });
      setNotice(decision === "accepted" ? (r.lead_id ? "Accepted, and added to your leads." : "Accepted. There is no contact yet, so no lead was created.") : "Decision recorded.");
      setOpen(await api<OpportunityDetail>(`/opportunities/${open.id}`)); await load();
    } catch (e) { fail(e, "Could not record that."); } finally { setBusy(false); }
  }

  async function addSignal(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!open) return;
    const form = e.currentTarget; const f = new FormData(form);
    setBusy(true); setError(null);
    try {
      await api("/opportunities/signals", { method: "POST", json: {
        company_id: open.company_id, signal_type: String(f.get("type")), description: String(f.get("description") ?? "").trim(),
        source_url: String(f.get("url") ?? "").trim() || null, signal_date: String(f.get("date") ?? "") || null } });
      form.reset(); setNotice("Signal saved. It is used the next time you assess this company.");
    } catch (err) { fail(err, "Could not save the signal."); } finally { setBusy(false); }
  }

  if (!data) return error ? <Alert>{error}</Alert> : <Spinner />;
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  const sel = "min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm";
  const r = open?.report;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Opportunities</h1>
        <p className="mt-1 max-w-2xl text-sm text-fg-muted">
          Is a company worth pursuing, and how likely is it to buy? Fit, contact, need, buying signals, likelihood and data confidence are judged separately, with the evidence beside each claim. A strong fit is not buying intent, and nothing here predicts that a company will buy.{" "}<a className="text-accent underline underline-offset-4" href="/opportunities/compare">Compare companies or see a timeline</a>.
        </p>
      </div>
      {error && <Alert>{error}</Alert>}
      {notice && <Alert tone="info">{notice}</Alert>}
      {working && <Alert tone="info">{working}</Alert>}

      {canEdit && (
        <Card title="Assess a company">
          {icps.length === 0 ? <p className="text-sm text-fg-muted">Mark an ICP as active (approved) on the ICPs page first.</p> : (
            <div className="flex flex-wrap items-end gap-3">
              <div>
                <label htmlFor="a-company" className="block text-sm font-medium">Company</label>
                <select id="a-company" value={pick.company} onChange={(e) => setPick({ ...pick, company: e.target.value })} className={`mt-1.5 ${sel}`}>
                  <option value="">Choose…</option>{companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </div>
              <div>
                <label htmlFor="a-icp" className="block text-sm font-medium">Against ICP</label>
                <select id="a-icp" value={pick.icp} onChange={(e) => setPick({ ...pick, icp: e.target.value })} className={`mt-1.5 ${sel}`}>
                  <option value="">Choose…</option>{icps.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
                </select>
              </div>
              <Button disabled={busy || !pick.company || !pick.icp} onClick={() => assess(pick.company, pick.icp)}>Assess</Button>
            </div>
          )}
        </Card>
      )}

      <div className="flex flex-wrap gap-3">
        <select aria-label="Likelihood" value={filter.likelihood} onChange={(e) => { setFilter({ ...filter, likelihood: e.target.value }); setPage(1); }} className={sel}>
          <option value="">Any likelihood</option>{(Object.keys(LIKELIHOOD) as Likelihood[]).map((k) => <option key={k} value={k}>{LIKELIHOOD[k].label}</option>)}
        </select>
        <select aria-label="Decision" value={filter.decision} onChange={(e) => { setFilter({ ...filter, decision: e.target.value }); setPage(1); }} className={sel}>
          <option value="">Any decision</option>{Object.entries(DECISION).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>

      {data.items.length === 0 ? <Card><p className="text-sm text-fg-muted">No assessments yet. Choose a company and an active ICP above.</p></Card> : (
        <ul className="space-y-3">
          {data.items.map((o) => (
            <li key={o.id}>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold">{o.company_name} <Badge tone={LIKELIHOOD[o.likelihood].tone}>{LIKELIHOOD[o.likelihood].label}</Badge></p>
                    <p className="mt-1 flex flex-wrap gap-2 text-xs text-fg-subtle">
                      <span>{FIT[o.company_fit] ?? o.company_fit}</span>·<span>Contact: {o.contact_fit ? (FIT[o.contact_fit] ?? o.contact_fit) : "not checked"}</span>·<span>Data confidence: {o.data_confidence}</span>·<span>{DECISION[o.decision]}</span>·<span>{o.icp_name}</span>·<span>{new Date(o.assessed_at).toLocaleDateString()}</span>
                    </p>
                    {o.next_action && <p className="mt-2 text-sm text-fg-muted">Next: {o.next_action}</p>}
                  </div>
                  <Button variant="secondary" onClick={() => (open?.id === o.id ? setOpen(null) : openReport(o.id))} aria-expanded={open?.id === o.id}>{open?.id === o.id ? "Close report" : "Open report"}</Button>
                </div>

                {open?.id === o.id && r && (
                  <div className="mt-5 space-y-5 border-t border-border pt-5 text-sm">
                    <Alert tone="info"><strong>{LIKELIHOOD[r.likelihood.category].label}.</strong> {r.likelihood.explanation}</Alert>

                    <section aria-labelledby="sec-fit">
                      <h3 id="sec-fit" className="font-semibold">1. Company fit: {FIT[r.company_fit.label] ?? r.company_fit.label}</h3>
                      {r.company_fit.criteria.length === 0 && <p className="text-fg-muted">The ICP has no industry, region or size criteria to check.</p>}
                      <ul className="mt-1 space-y-1">
                        {r.company_fit.criteria.map((c) => (
                          <li key={c.criterion}><Badge tone={c.status === "match" ? "bg-accent-soft text-accent-hover" : c.status === "mismatch" ? "bg-warn-soft text-warn" : undefined}>{c.status === "unknown" ? "unknown" : c.status}</Badge>{" "}
                            <span className="font-medium">{c.criterion}</span>: {c.note} <span className="text-fg-subtle">(wanted: {c.icp.join(", ")}; company: {c.company_value ?? "not recorded"}; source: {c.source})</span></li>
                        ))}
                      </ul>
                      {r.company_fit.exclusions_hit.length > 0 && <p className="mt-1 text-warn">Matches an exclusion: {r.company_fit.exclusions_hit.join(", ")}.</p>}
                    </section>

                    <section aria-labelledby="sec-contact">
                      <h3 id="sec-contact" className="font-semibold">2. Contact fit: {FIT[r.contact_fit.label] ?? r.contact_fit.label}</h3>
                      {r.contact_fit.best ? (
                        <p>{r.contact_fit.best.name}{r.contact_fit.best.title ? `, ${r.contact_fit.best.title}` : ""}, {r.contact_fit.best.reason} <span className="text-fg-subtle">{r.contact_fit.best.email ? `${r.contact_fit.best.email} (${r.contact_fit.best.email_state.replace("_", " ")})` : "no email known"}</span></p>
                      ) : null}
                      {r.contact_fit.note && <p className="text-fg-muted">{r.contact_fit.note}</p>}
                    </section>

                    <section aria-labelledby="sec-need">
                      <h3 id="sec-need" className="font-semibold">3. Need evidence</h3>
                      {r.need_evidence.length === 0 ? <p className="text-fg-muted">No quoted evidence of a need was found.</p> : (
                        <ul className="mt-1 space-y-2">{r.need_evidence.map((n, i) => (
                          <li key={i}>{n.statement} {n.pain_point && <span className="text-fg-subtle">(pain point: {n.pain_point})</span>}<br />
                            <span className="text-fg-muted">“{n.quote}”</span> {n.url && <a className="underline" href={n.url} target="_blank" rel="noreferrer noopener">source</a>}</li>
                        ))}</ul>
                      )}
                      {r.hypotheses.length > 0 && <p className="mt-2 text-fg-muted"><span className="font-medium">Hypotheses, not evidence: </span>{r.hypotheses.join("; ")}</p>}
                    </section>

                    <section aria-labelledby="sec-signals">
                      <h3 id="sec-signals" className="font-semibold">4. Buying signals</h3>
                      {r.buying_signals.length === 0 ? <p className="text-fg-muted">No buying signals were found. Fit alone does not show intent to buy.</p> : (
                        <ul className="mt-1 space-y-2">{r.buying_signals.map((s, i) => (
                          <li key={i}><Badge>{s.type.replace("_", " ")}</Badge> {s.statement} <span className="text-fg-subtle">· {s.date ? `dated ${s.date}${s.recent ? "" : " (over a year ago)"}` : "no date stated"} · {s.origin}</span><br />
                            {s.quote && <span className="text-fg-muted">“{s.quote}”</span>} {s.url && <a className="underline" href={s.url} target="_blank" rel="noreferrer noopener">source</a>}</li>
                        ))}</ul>
                      )}
                    </section>

                    <section aria-labelledby="sec-likelihood">
                      <h3 id="sec-likelihood" className="font-semibold">5. Purchase likelihood: {LIKELIHOOD[r.likelihood.category].label}</h3>
                      {r.likelihood.drivers.length > 0 && <p><span className="font-medium">Supporting: </span>{r.likelihood.drivers.join("; ")}.</p>}
                      {r.likelihood.counter_indicators.length > 0 && <p><span className="font-medium">Against or missing: </span>{r.likelihood.counter_indicators.join(" ")}</p>}
                      <p className="text-xs text-fg-subtle">Decided by one fixed rule set (version {open.policy_version}) from the checked evidence above. It cannot be changed in settings, and your decision below does not alter it.</p>
                    </section>

                    <section aria-labelledby="sec-conf">
                      <h3 id="sec-conf" className="font-semibold">6. Data confidence: {r.data_confidence.label}</h3>
                      <ul className="list-disc pl-5 text-fg-muted">{r.data_confidence.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
                    </section>

                    {r.unknowns.length > 0 && <section><h3 className="font-semibold">Unknowns</h3><ul className="list-disc pl-5 text-fg-muted">{r.unknowns.map((x) => <li key={x}>{x}</li>)}</ul></section>}
                    {r.risks.length > 0 && <section><h3 className="font-semibold">Risks and counter-evidence</h3><ul className="list-disc pl-5 text-fg-muted">{r.risks.map((x) => <li key={x}>{x}</li>)}</ul></section>}

                    <section>
                      <h3 className="font-semibold">Recommended action</h3>
                      <p>{r.next_action}</p>
                      <p className="text-fg-muted">Channel: {r.recommended_channel}</p>
                      {r.offer_angle && <p className="text-fg-muted"><span className="font-medium">Suggested offer angle (a suggestion, not a finding): </span>{r.offer_angle}</p>}
                    </section>

                    <section>
                      <h3 className="font-semibold">Sources</h3>
                      {r.sources.length === 0 ? <p className="text-fg-muted">No pages were read.</p> : <ul className="text-fg-muted">{r.sources.map((s) => <li key={s.url}><a className="underline" href={s.url} target="_blank" rel="noreferrer noopener">{s.title ?? s.url}</a> · read {new Date(s.retrieved_at).toLocaleString()}</li>)}</ul>}
                      <p className="text-xs text-fg-subtle">Last researched {new Date(r.last_researched_at).toLocaleString()} against ICP “{r.icp.name}” (version {open.icp_version_number}).</p>
                    </section>

                    {canEdit && (
                      <section className="space-y-3 border-t border-border pt-4">
                        <h3 className="font-semibold">Your decision {open.decision !== "open" && <Badge>{DECISION[open.decision]}</Badge>}</h3>
                        <Field id="d-reason" label="Reason (optional)" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={1000} />
                        <div className="flex flex-wrap gap-2">
                          <Button disabled={busy} onClick={() => decide("accepted")}>Accept</Button>
                          <Button variant="secondary" disabled={busy} onClick={() => decide("research_more")}>Needs more research</Button>
                          <Button variant="ghost" disabled={busy} onClick={() => decide("rejected")}>Reject</Button>
                          <Button variant="secondary" disabled={busy || !!working || !open.icp_id} onClick={() => open.icp_id && assess(open.company_id, open.icp_id)}>Reassess</Button>
                        </div>
                        <form onSubmit={addSignal} className="grid gap-3 sm:grid-cols-[1fr_2fr_2fr_1fr_auto] sm:items-end">
                          <div><label htmlFor="sg-type" className="block text-sm font-medium">Add a signal you found</label>
                            <select id="sg-type" name="type" className={`mt-1.5 w-full ${sel}`}>{SIGNAL_TYPES.map((t) => <option key={t} value={t}>{t.replace("_", " ")}</option>)}</select></div>
                          <Field id="sg-desc" name="description" label="What happened" required minLength={3} maxLength={1000} />
                          <Field id="sg-url" name="url" type="url" label="Source address" hint="With a date, this counts as credible" />
                          <Field id="sg-date" name="date" type="date" label="Date" />
                          <Button type="submit" variant="secondary" disabled={busy}>Save signal</Button>
                        </form>
                      </section>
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
          <span>Page {page} of {pages} · {data.total} assessments</span>
          <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
        </div>
      )}
    </div>
  );
}

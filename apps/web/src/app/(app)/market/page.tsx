"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, Spinner } from "@/components/ui";
import { api, ApiError, type Competitor, type ResearchRun, type Segment } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function MarketPage() {
  const { can } = useAuth();
  const canEdit = can("manage_intelligence");
  const [competitors, setCompetitors] = useState<Competitor[] | null>(null);
  const [segments, setSegments] = useState<Segment[] | null>(null);
  const [runs, setRuns] = useState<ResearchRun[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const [c, s, r] = await Promise.all([
      api<Competitor[]>("/market/competitors"), api<Segment[]>("/market/segments"), api<ResearchRun[]>("/research/runs"),
    ]);
    setCompetitors(c); setSegments(s); setRuns(r);
  }, []);

  useEffect(() => { load().catch(() => setError("Could not load market intelligence.")); }, [load]);

  const active = runs.some((r) => (r.research_type === "competitor" || r.research_type === "segmentation") && (r.status === "queued" || r.status === "running"));
  useEffect(() => {
    if (!active) return;
    const t = setTimeout(() => load().catch(() => undefined), 2500);
    return () => clearTimeout(t);
  }, [active, runs, load]);

  const latestFailure = runs.find((r) => (r.research_type === "competitor" || r.research_type === "segmentation") && r.status === "failed");

  async function addCompetitor(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    setBusy(true); setError(null);
    try {
      await api("/market/competitors", { method: "POST", json: { website_url: String(f.get("url") ?? ""), name: String(f.get("name") ?? "").trim() || null } });
      form.reset(); await load();
    } catch (err) { setError(err instanceof ApiError ? err.message : "Could not add the competitor."); } finally { setBusy(false); }
  }

  async function remove(id: string) {
    setError(null);
    try { await api(`/market/competitors/${id}`, { method: "DELETE" }); await load(); }
    catch (err) { setError(err instanceof ApiError ? err.message : "Could not remove it."); }
  }

  async function generate() {
    setBusy(true); setError(null);
    try { await api("/market/segments/generate", { method: "POST" }); await load(); }
    catch (err) { setError(err instanceof ApiError ? err.message : "Could not start."); } finally { setBusy(false); }
  }

  async function setSegment(id: string, status: Segment["status"]) {
    try { await api(`/market/segments/${id}`, { method: "PATCH", json: { status } }); await load(); }
    catch (err) { setError(err instanceof ApiError ? err.message : "Could not update the segment."); }
  }

  if (!competitors || !segments) return error ? <Alert>{error}</Alert> : <Spinner />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Market and competitors</h1>
        <p className="mt-1 text-sm text-fg-muted">Add competitor websites and ProspectOS summarises each from its own pages. It does not search the web for you, and it does not state market sizes.</p>
      </div>
      {error && <Alert>{error}</Alert>}
      {latestFailure && <Alert tone="warn">The last research run failed: {latestFailure.error}</Alert>}
      {active && <Spinner label="Research running…" />}

      <Card title="Competitors">
        {canEdit && (
          <form onSubmit={addCompetitor} className="mb-5 grid gap-4 sm:grid-cols-[2fr_1fr_auto] sm:items-end">
            <Field id="c-url" name="url" label="Competitor website" placeholder="competitor.com" required />
            <Field id="c-name" name="name" label="Name (optional)" />
            <Button type="submit" disabled={busy}>Add</Button>
          </form>
        )}
        {competitors.length === 0 ? (
          <p className="text-sm text-fg-muted">No competitors yet.</p>
        ) : (
          <ul className="space-y-4">
            {competitors.map((c) => (
              <li key={c.id} className="rounded-lg border border-border p-4 text-sm">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-semibold text-fg">{c.name}</p>
                    {c.website_url && <a href={c.website_url} target="_blank" rel="noreferrer" className="text-xs text-accent underline underline-offset-4">{c.website_url}</a>}
                  </div>
                  {canEdit && <Button variant="ghost" onClick={() => remove(c.id)} aria-label={`Remove ${c.name}`}>Remove</Button>}
                </div>
                {c.positioning && <p className="mt-2 text-fg-muted"><span className="text-fg-subtle">Positioning: </span>{c.positioning}</p>}
                {!c.positioning && c.description && <p className="mt-2 text-fg-muted">{c.description}</p>}
                {!c.positioning && !c.description && !c.research_run_id && <p className="mt-2 text-fg-subtle">Not summarised yet.</p>}
                {c.strengths.length > 0 && <p className="mt-2 text-fg-muted"><span className="text-fg-subtle">Claimed strengths: </span>{c.strengths.join("; ")}</p>}
                {c.weaknesses.length > 0 && <p className="mt-1 text-fg-muted"><span className="text-fg-subtle">Limitations they state: </span>{c.weaknesses.join("; ")}</p>}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title="Segment hypotheses" action={canEdit && <Button variant="secondary" onClick={generate} disabled={busy || active}>Propose segments</Button>}>
        <p className="mb-4 text-xs text-fg-subtle">Proposed from your business profile and competitors. These are suggestions to accept or reject, not measured markets.</p>
        {segments.length === 0 ? (
          <p className="text-sm text-fg-muted">No segments yet. Needs a business profile and an AI key.</p>
        ) : (
          <ul className="space-y-3">
            {segments.map((s) => (
              <li key={s.id} className="rounded-lg border border-border p-4 text-sm">
                <div className="flex items-center justify-between gap-3">
                  <p className="font-semibold text-fg">{s.name} <span className="ml-2 text-xs font-normal text-fg-subtle">priority {s.priority} · {s.status}</span></p>
                  {canEdit && (
                    <div className="flex gap-2">
                      <Button variant="secondary" disabled={s.status === "accepted"} onClick={() => setSegment(s.id, "accepted")}>Accept</Button>
                      <Button variant="ghost" disabled={s.status === "rejected"} onClick={() => setSegment(s.id, "rejected")}>Reject</Button>
                    </div>
                  )}
                </div>
                {s.description && <p className="mt-1.5 text-fg-muted">{s.description}</p>}
                <p className="mt-1.5 text-xs text-fg-subtle">
                  {[["Industries", s.criteria.industries], ["Sizes", s.criteria.company_sizes], ["Regions", s.criteria.regions]]
                    .filter(([, v]) => Array.isArray(v) && v.length).map(([k, v]) => `${k}: ${(v as string[]).join(", ")}`).join(" · ")}
                </p>
                {s.criteria.rationale && <p className="mt-1 text-xs text-fg-subtle">Why: {s.criteria.rationale}</p>}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";

import { Alert, Card, Spinner } from "@/components/ui";
import { api } from "@/lib/api";

type Coverage = {
  researched_on: string; caveat: string;
  countries: { country: string; region: string; priority: number; note: string; sources: { name: string; url: string; kind: string; access: string; cost: string; automation: string }[] }[];
  baseline_sources: { name: string; status: string; note: string }[];
  measured: { companies_by_country: Record<string, number>; companies_with_website_by_country: Record<string, number>; people_by_country: Record<string, number>; companies_by_source: Record<string, number>; market_map: Record<string, Record<string, number>>; priority_countries_without_data: string[] };
};
type Providers = { providers: { name: string; purpose: string; status: string; configured: boolean; successful_calls: number; last_success_at: string | null; cost: string; card_required: string; note: string; url: string }[]; budget: string };

export default function SourcesPage() {
  const [cov, setCov] = useState<Coverage | null>(null);
  const [prov, setProv] = useState<Providers | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    Promise.all([api<Coverage>("/coverage"), api<Providers>("/integrations")]).then(([c, p]) => { setCov(c); setProv(p); }).catch(() => setError("Could not load source information."));
  }, []);
  if (!cov || !prov) return error ? <Alert>{error}</Alert> : <Spinner />;
  const m = cov.measured;
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Sources and coverage</h1>
        <p className="mt-1 max-w-2xl text-sm text-fg-muted">{cov.caveat}</p>
      </div>
      <Card title="What this workspace holds, by country">
        <p className="text-sm text-fg-muted">A count of your own records, not a measure of how many companies exist in a country.</p>
        <table className="mt-3 w-full text-sm">
          <thead><tr className="text-left text-xs text-fg-muted"><th>Country</th><th>Companies</th><th>With a website</th><th>People</th></tr></thead>
          <tbody>
            {Object.keys(m.companies_by_country).length === 0 && <tr><td colSpan={4} className="py-2 text-fg-muted">No companies yet.</td></tr>}
            {Object.entries(m.companies_by_country).map(([c, n]) => (
              <tr key={c} className="border-t border-border"><td className="py-1.5">{c}</td><td>{n}</td><td>{m.companies_with_website_by_country[c] ?? 0}</td><td>{m.people_by_country[c] ?? 0}</td></tr>
            ))}
          </tbody>
        </table>
        {m.priority_countries_without_data.length > 0 && <p className="mt-3 text-sm text-fg-muted">Priority countries with no data yet: {m.priority_countries_without_data.join(", ")}.</p>}
        <p className="mt-1 text-xs text-fg-muted">By source: {Object.entries(m.companies_by_source).map(([k, v]) => `${k} ${v}`).join(" · ") || "none"}</p>
      </Card>
      <Card title="Market map">
        <p className="text-sm text-fg-muted">Your companies by country and industry. Empty cells mean you hold none, not that none exist.</p>
        {Object.keys(m.market_map).length === 0 ? <p className="mt-2 text-sm text-fg-muted">No companies yet.</p> : (
          <ul className="mt-3 space-y-2 text-sm">{Object.entries(m.market_map).map(([c, inds]) => (
            <li key={c}><span className="font-medium">{c}</span>: {Object.entries(inds).map(([i, n]) => `${i} (${n})`).join(" · ")}</li>
          ))}</ul>
        )}
      </Card>
      <Card title={`Country sources researched (${cov.researched_on})`}>
        <p className="text-sm text-fg-muted">These are official portals that were researched. None is integrated or read automatically. Use them by hand to check a company, and import what you find as CSV.</p>
        <ul className="mt-3 space-y-3 text-sm">
          {cov.countries.map((c) => (
            <li key={c.country} className="rounded-lg border border-border p-3">
              <div className="font-medium">{c.country} <span className="text-xs font-normal text-fg-muted">· {c.region} · {c.note}</span></div>
              {c.sources.map((s) => (
                <div key={s.name} className="mt-1 text-fg-muted">
                  <a className="text-accent underline" href={s.url} target="_blank" rel="noreferrer noopener">{s.name}</a> · {s.access} Cost: {s.cost}. Automation: {s.automation}.
                </div>
              ))}
            </li>
          ))}
        </ul>
        <h3 className="mt-4 text-sm font-medium">Sources that work today</h3>
        <ul className="mt-1 list-disc pl-5 text-sm text-fg-muted">{cov.baseline_sources.map((b) => <li key={b.name}>{b.name} ({b.status}): {b.note}</li>)}</ul>
      </Card>
      <Card title="Providers">
        <p className="text-sm text-fg-muted">{prov.budget}</p>
        <ul className="mt-3 divide-y divide-border text-sm">
          {prov.providers.map((p) => (
            <li key={p.name} className="py-2.5">
              <div className="font-medium">{p.name} <span className="ml-2 rounded-full border border-border px-2 py-0.5 text-xs font-normal">{p.status}</span></div>
              <div className="text-fg-muted">{p.purpose}. Cost: {p.cost}. Card needed: {p.card_required}. {p.note}{p.successful_calls ? ` ${p.successful_calls} successful call(s) recorded here.` : ""}</div>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

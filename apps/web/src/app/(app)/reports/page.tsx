"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Alert, Card, Spinner } from "@/components/ui";
import { Button } from "@/components/ui";
import { api, downloadFile } from "@/lib/api";

type Metric = { id: string; label: string; value: number | null; numerator: number | null; denominator: number | null; definition: string; link: string; note: string | null };
type Report = { window_days: number; metrics: Metric[]; distributions: Record<string, Record<string, number>>; unsupported: string[]; notes: string[] };
const DIST: Record<string, string> = { likelihood: "Purchase likelihood", data_confidence: "Data confidence", company_fit: "Company fit", assessed_by_country: "By country", assessed_by_industry: "By industry", assessed_by_icp: "By ICP", pipeline_now: "Pipeline now" };

export default function ReportsPage() {
  const [days, setDays] = useState(90);
  const [data, setData] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { setData(null); api<Report>(`/analytics/report?days=${days}`).then(setData).catch(() => setError("Could not load the report. Your role may not include analytics.")); }, [days]);
  if (!data) return error ? <Alert>{error}</Alert> : <Spinner />;
  const show = (m: Metric) => (m.value === null ? "Not enough data" : m.denominator !== null && m.id !== "assessed" ? `${Math.round(m.value * 1000) / 10}%` : String(m.value));
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Reports</h1>
        <p className="mt-1 max-w-2xl text-sm text-fg-muted">Each figure counts records in this workspace and says exactly what it counts. A draft is not a sent message, and Won is an outcome a person recorded.</p>
      </div>
      <label className="text-sm">Time window{" "}
        <select className="min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm" value={days} onChange={(e) => setDays(Number(e.target.value))}>
          <option value={30}>Last 30 days</option><option value={90}>Last 90 days</option><option value={365}>Last year</option><option value={0}>All time</option>
        </select>
      </label>
      <Button variant="secondary" onClick={() => downloadFile(`/analytics/report.csv?days=${days}`, "prospectos-report.csv").catch(() => setError("Could not download the report."))}>Download this report (CSV)</Button>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data.metrics.map((m) => (
          <Card key={m.id} title={m.label}>
            <div className="text-2xl font-semibold">{show(m)}</div>
            {m.denominator !== null && <div className="text-xs text-fg-muted">{m.numerator} of {m.denominator}</div>}
            <p className="mt-2 text-xs text-fg-muted">{m.definition}</p>
            {m.note && <p className="mt-1 text-xs text-warn">{m.note}</p>}
            <Link className="mt-2 inline-block text-xs text-accent underline" href={m.link}>See the records</Link>
          </Card>
        ))}
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {Object.entries(data.distributions).map(([k, v]) => (
          <Card key={k} title={DIST[k] ?? k}>
            {Object.keys(v).length === 0 ? <p className="text-sm text-fg-muted">No data yet.</p> : (
              <ul className="text-sm">{Object.entries(v).sort((a, b) => b[1] - a[1]).map(([name, n]) => <li key={name} className="flex justify-between border-t border-border py-1 first:border-0"><span>{name.replace(/_/g, " ")}</span><span>{n}</span></li>)}</ul>
            )}
          </Card>
        ))}
      </div>
      <Card title="Not available">
        <ul className="list-disc pl-5 text-sm text-fg-muted">{data.unsupported.map((u) => <li key={u}>{u}</li>)}</ul>
        {data.notes.map((n) => <p key={n} className="mt-2 text-xs text-fg-muted">{n}</p>)}
      </Card>
    </div>
  );
}

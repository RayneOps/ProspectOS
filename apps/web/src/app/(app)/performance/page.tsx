"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Alert, Card, Spinner } from "@/components/ui";
import { api, ApiError, type Overview } from "@/lib/api";

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded-lg border border-border p-4">
      <p className="text-2xl font-semibold tabular-nums">{value}</p>
      <p className="text-sm text-fg-muted">{label}</p>
    </div>
  );
}

const pairs = (o: Record<string, number>) => Object.entries(o).map(([k, v]) => `${k.replace(/_/g, " ")}: ${v}`).join(" · ") || "none yet";

export default function PerformancePage() {
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<Overview>("/analytics/overview").then(setData).catch((e) => setError(e instanceof ApiError ? e.message : "Could not load performance."));
  }, []);

  if (error) return <Alert>{error}</Alert>;
  if (!data) return <Spinner />;
  const f = data.funnel;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Performance</h1>
        <p className="mt-1 text-sm text-fg-muted">Counts of what is in this workspace. Nothing is estimated, and rates appear only when there is enough data to mean something.</p>
      </div>

      <Card title="Funnel">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <Stat label="Companies" value={f.companies} /><Stat label="Contacts" value={f.contacts} /><Stat label="Leads" value={f.leads} />
          <Stat label="Messages sent" value={f.messages_sent} /><Stat label="Replies" value={f.replies} /><Stat label="Meetings" value={f.meetings} />
        </div>
        <p className="mt-3 text-sm text-fg-muted">Leads by status: {pairs(f.leads_by_status)}</p>
        <ul className="mt-3 space-y-1 text-sm">
          {data.rates.map((r) => (
            <li key={r.label}><span className="font-medium">{r.label}:</span>{" "}
              {r.value === null ? <span className="text-fg-subtle">not shown. {r.reason}</span> : <span>{(r.value * 100).toFixed(1)}% ({r.numerator} of {r.denominator})</span>}
            </li>
          ))}
        </ul>
      </Card>

      <Card title="What to do next">
        {data.recommendations.length === 0 ? <p className="text-sm text-fg-muted">Nothing to suggest from your current data.</p> : (
          <ul className="space-y-4">
            {data.recommendations.map((r) => (
              <li key={r.id} className="text-sm">
                <p className="font-semibold">{r.title}</p>
                <p className="text-fg-muted">{r.detail}</p>
                <p className="text-xs text-fg-subtle">Based on: {r.evidence}</p>
                <Link href={r.link} className="text-accent underline underline-offset-4">Go there</Link>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <div className="grid gap-6 sm:grid-cols-2">
        <Card title={`AI usage, last ${data.usage.window_days} days`}>
          {data.usage.by_model.length === 0 ? <p className="text-sm text-fg-muted">No AI calls recorded.</p> : (
            <ul className="space-y-1 text-sm">{data.usage.by_model.map((m) => <li key={m.model ?? "unknown"}>{m.model ?? "unknown model"}: {m.tokens.toLocaleString()} tokens in {m.requests} request(s)</li>)}</ul>
          )}
          <p className="mt-2 text-xs text-fg-subtle">{data.usage.cost_note}</p>
        </Card>
        <Card title="Research and agent runs">
          <p className="text-sm text-fg-muted">Research runs: {pairs(data.research.runs_by_status)}</p>
          <p className="mt-1 text-sm text-fg-muted">Competitors tracked: {data.research.competitors}</p>
          <p className="mt-1 text-sm text-fg-muted">Agent runs: {pairs(data.agents.runs_by_status)}</p>
        </Card>
      </div>
      {data.notes.map((n) => <p key={n} className="text-xs text-fg-subtle">{n}</p>)}
    </div>
  );
}

"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Alert, Button, Card, EmptyState, PageHeader } from "@/components/ui";
import { api, ApiError, type Company, type CompareRow } from "@/lib/api";

const ROWS: [string, (r: CompareRow) => string][] = [
  ["Country", (r) => r.country ?? "Unknown"], ["Industry", (r) => r.industry ?? "Unknown"],
  ["Company fit", (r) => r.company_fit ?? "Not assessed"], ["Contact fit", (r) => r.contact_fit ?? "—"],
  ["Purchase likelihood", (r) => (r.likelihood ?? "Not assessed").replace(/_/g, " ")], ["Data confidence", (r) => r.data_confidence ?? "—"],
  ["Quoted need evidence", (r) => String(r.need_evidence)], ["Dated buying signals", (r) => String(r.dated_signals)],
  ["Unknowns", (r) => String(r.unknowns)], ["Risks", (r) => String(r.risks)], ["People known", (r) => String(r.people)],
  ["Your decision", (r) => (r.decision ?? "—").replace(/_/g, " ")], ["Pipeline", (r) => r.pipeline_status ?? "Not in pipeline"],
  ["Strongest need", (r) => r.top_need ?? "None quoted"], ["Next action", (r) => r.next_action ?? "—"],
];

export default function ComparePage() {
  const [companies, setCompanies] = useState<Company[]>([]);
  const [picked, setPicked] = useState<string[]>([]);
  const [rows, setRows] = useState<CompareRow[] | null>(null);
  const [events, setEvents] = useState<{ company: string; events: { at: string; kind: string; summary: string }[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api<Company[]>("/prospecting/companies").then(setCompanies).catch(() => setError("Could not load companies.")); }, []);

  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length < 5 ? [...p, id] : p));
  async function compare() {
    setError(null);
    try { setRows((await api<{ companies: CompareRow[] }>(`/insights/compare?company_ids=${picked.join(",")}`)).companies); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Could not compare."); }
  }
  async function timeline(id: string) {
    setError(null);
    try { setEvents(await api(`/insights/timeline?company_id=${id}`)); } catch (e) { setError(e instanceof ApiError ? e.message : "Could not load the timeline."); }
  }
  return (
    <div className="space-y-6">
      <PageHeader title="Compare and timeline" description="Put two to five companies side by side using their latest assessments, or follow one company’s history from the day it was added." action={<Link href="/opportunities" className="text-sm text-accent underline underline-offset-4">Back to opportunities</Link>} />
      {error && <Alert>{error}</Alert>}
      <Card title="Choose companies">
        {companies.length === 0 ? <EmptyState title="No companies yet">Add companies in Discovery first.</EmptyState> : (
          <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {companies.map((c) => (
              <li key={c.id} className="flex items-center justify-between gap-2 rounded-lg border border-border p-2 text-sm">
                <label className="flex items-center gap-2"><input type="checkbox" checked={picked.includes(c.id)} onChange={() => toggle(c.id)} />{c.name}</label>
                <Button variant="ghost" onClick={() => timeline(c.id)}>Timeline</Button>
              </li>
            ))}
          </ul>
        )}
        <div className="mt-3"><Button disabled={picked.length < 2} onClick={compare}>Compare {picked.length || ""} selected</Button></div>
      </Card>
      {rows && (
        <div className="overflow-x-auto rounded-xl border border-border bg-surface">
          <table className="w-full min-w-[40rem] text-sm">
            <thead><tr className="bg-bg text-left"><th className="p-3 font-medium text-fg-muted">&nbsp;</th>{rows.map((r) => <th key={r.company_id} className="p-3 font-semibold">{r.company}</th>)}</tr></thead>
            <tbody>{ROWS.map(([label, f]) => (
              <tr key={label} className="border-t border-border align-top"><th scope="row" className="p-3 text-left font-medium text-fg-muted">{label}</th>{rows.map((r) => <td key={r.company_id} className="p-3">{f(r)}</td>)}</tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {events && (
        <Card title={`Timeline: ${events.company}`}>
          <ol className="divide-y divide-border text-sm">{events.events.map((e, i) => (
            <li key={i} className="flex gap-4 py-2"><time className="w-44 shrink-0 text-xs text-fg-muted">{new Date(e.at).toLocaleString()}</time><span>{e.summary}</span></li>
          ))}</ol>
        </Card>
      )}
    </div>
  );
}

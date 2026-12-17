"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import { Alert, Button, Card, Spinner } from "@/components/ui";
import { api, ApiError, type AssistantPage, type AssistantTask, type Company } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const LABEL: Record<string, string> = { draft_outreach: "Write an outreach draft", assess_company: "Assess this company", find_people: "Find people at this company" };

export default function AssistantPage() {
  const { can } = useAuth();
  const canAsk = can("manage_prospecting");
  const [data, setData] = useState<AssistantPage | null>(null);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [text, setText] = useState("");
  const [pin, setPin] = useState("");
  const [current, setCurrent] = useState<AssistantTask | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const load = useCallback(async () => setData(await api<AssistantPage>("/assistant/tasks?page_size=20")), []);
  useEffect(() => { load().catch(() => setError("Could not load your earlier requests.")); api<Company[]>("/prospecting/companies").then(setCompanies).catch(() => undefined); return () => { if (timer.current) clearTimeout(timer.current); }; }, [load]);

  const name = (id: string) => companies.find((c) => c.id === id)?.name ?? "a company";
  const fail = (e: unknown, fb: string) => setError(e instanceof ApiError ? e.message : fb);

  const follow = useCallback((id: string) => {
    api<AssistantTask>(`/assistant/tasks/${id}`).then((t) => {
      setCurrent(t);
      if (t.status === "queued" || t.status === "running") timer.current = setTimeout(() => follow(id), 3000); else { setBusy(false); load().catch(() => undefined); }
    }).catch((e) => { setBusy(false); fail(e, "Lost track of the request."); });
  }, [load]);

  async function ask(e: FormEvent) {
    e.preventDefault();
    if (text.trim().length < 3) return;
    setBusy(true); setError(null);
    try {
      const t = await api<AssistantTask>("/assistant/tasks", { method: "POST", json: { request: text.trim(), company_ids: pin ? [pin] : [], parent_task_id: current && current.status !== "failed" ? current.id : null } });
      setCurrent(t); setText(""); follow(t.id);
    } catch (err) { setBusy(false); fail(err, "Could not send that."); }
  }
  async function act(index: number, decision: "approve" | "dismiss") {
    if (!current) return;
    setError(null);
    try { await api(`/assistant/tasks/${current.id}/actions/${index}`, { method: "POST", json: { decision } }); setCurrent(await api<AssistantTask>(`/assistant/tasks/${current.id}`)); }
    catch (err) { fail(err, "Could not do that."); }
  }

  if (!data) return error ? <Alert>{error}</Alert> : <Spinner />;
  const res = current?.result;
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Assistant</h1>
        <p className="mt-1 max-w-2xl text-sm text-fg-muted">
          Ask about the companies, people and assessments in this workspace. It answers only from your own records, says what is missing, and can suggest next steps. Nothing it suggests runs until you approve it, and it never sends messages.
        </p>
      </div>
      {error && <Alert>{error}</Alert>}
      {canAsk ? (
        <form onSubmit={ask} className="space-y-3">
          <textarea aria-label="Your request" rows={3} maxLength={2000} className="w-full rounded-lg border border-border-strong bg-surface p-3 text-sm" placeholder="For example: Which assessed companies are worth contacting first, and what is missing for the others?" value={text} onChange={(e) => setText(e.target.value)} />
          <div className="flex flex-wrap items-center gap-3">
            <select aria-label="Focus on a company" className="min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm" value={pin} onChange={(e) => setPin(e.target.value)}>
              <option value="">No specific company</option>{companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <Button disabled={busy || text.trim().length < 3}>{busy ? "Working…" : current ? "Ask a follow-up" : "Ask"}</Button>
            {current && <Button type="button" variant="ghost" onClick={() => setCurrent(null)}>New conversation</Button>}
          </div>
          <p className="text-xs text-fg-muted">Each request counts toward your daily AI limit and usually takes under two minutes.</p>
        </form>
      ) : <Alert tone="info">Your role can read earlier requests but cannot ask new ones.</Alert>}

      {current && (
        <Card title={current.request}>
          <ol className="mb-3 space-y-1 text-xs text-fg-muted">{current.steps.map((s, i) => <li key={i}>{s.step}: {s.detail}</li>)}</ol>
          {(current.status === "queued" || current.status === "running") && <Spinner label="Working" />}
          {current.status === "failed" && <Alert>{current.error ?? "The request failed."}</Alert>}
          {res?.answer && <p className="whitespace-pre-wrap text-sm">{res.answer}</p>}
          {res?.clarifying_question && <Alert tone="info">{res.clarifying_question}</Alert>}
          {res?.data_gaps && res.data_gaps.length > 0 && (
            <div className="mt-3"><h3 className="text-sm font-medium">What is missing</h3><ul className="list-disc pl-5 text-sm text-fg-muted">{res.data_gaps.map((g, i) => <li key={i}>{g}</li>)}</ul></div>
          )}
          {res?.citations && res.citations.length > 0 && (
            <p className="mt-3 text-xs text-fg-muted">Based on: {res.citations.map((c) => c.kind === "company" ? name(c.id) : `${c.kind} record`).join(", ")}</p>
          )}
          {res?.proposed_actions && res.proposed_actions.length > 0 && (
            <div className="mt-4 space-y-2">
              <h3 className="text-sm font-medium">Suggested next steps (need your approval)</h3>
              {res.proposed_actions.map((a, i) => (
                <div key={i} className="rounded-lg border border-border p-3 text-sm">
                  <div className="font-medium">{LABEL[a.action]}: {name(a.company_id)}{a.channel ? ` (${a.channel})` : ""}</div>
                  <div className="text-fg-muted">{a.reason}</div>
                  {a.status === "proposed" ? (
                    <div className="mt-2 flex gap-2"><Button disabled={!canAsk} onClick={() => act(i, "approve")}>Approve</Button><Button variant="ghost" onClick={() => act(i, "dismiss")}>Dismiss</Button></div>
                  ) : <div className="mt-1 text-xs text-fg-muted">{a.status === "approved" ? "Approved and started. Check the page for that step to see the result." : "Dismissed."}</div>}
                </div>
              ))}
            </div>
          )}
          {res?.limits && <p className="mt-3 text-xs text-fg-muted">{res.limits}{res.dropped_unverifiable_items ? ` ${res.dropped_unverifiable_items} item(s) that did not match your records were left out.` : ""}</p>}
        </Card>
      )}

      <div>
        <h2 className="text-sm font-medium">Earlier requests</h2>
        <ul className="mt-2 space-y-1 text-sm">
          {data.items.length === 0 && <li className="text-fg-muted">None yet.</li>}
          {data.items.map((t) => (
            <li key={t.id}><button className="text-left underline-offset-2 hover:underline" onClick={() => { setCurrent(t); }}>{t.request.slice(0, 120)}</button> <span className="text-xs text-fg-muted">· {t.status.replace("_", " ")} · {new Date(t.created_at).toLocaleString()}</span></li>
          ))}
        </ul>
      </div>
    </div>
  );
}

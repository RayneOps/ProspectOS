"use client";

import { useEffect, useState } from "react";

import { Alert, Button } from "@/components/ui";
import { api, ApiError, type Person } from "@/lib/api";

export function NotesEditor({ person, onSaved }: { person: Person; onSaved: () => void }) {
  const [notes, setNotes] = useState(person.notes ?? "");
  const [tags, setTags] = useState((person.tags ?? []).join(", "));
  const [history, setHistory] = useState<{ at: string; summary: string }[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loadHistory = () => api<{ at: string; summary: string }[]>(`/people/${person.id}/history`).then(setHistory).catch(() => undefined);
  useEffect(() => { loadHistory(); }, [person.id]); // eslint-disable-line react-hooks/exhaustive-deps

  async function save() {
    setError(null); setMsg(null);
    try {
      await api(`/people/${person.id}/notes`, { method: "PATCH", json: { notes, tags: tags.split(",").map((t) => t.trim()).filter(Boolean) } });
      setMsg("Saved."); onSaved(); loadHistory();
    } catch (e) { setError(e instanceof ApiError ? e.message : "Could not save."); }
  }
  return (
    <div className="space-y-2 border-t border-border pt-3">
      <p className="text-sm font-medium">Your notes and tags</p>
      <textarea aria-label="Notes" rows={2} maxLength={3000} className="w-full rounded-lg border border-border-strong bg-surface p-2 text-sm" value={notes} onChange={(e) => setNotes(e.target.value)} />
      <input aria-label="Tags, separated by commas" placeholder="Tags, separated by commas" className="min-h-10 w-full rounded-lg border border-border-strong bg-surface px-2 text-sm" value={tags} onChange={(e) => setTags(e.target.value)} />
      <div className="flex items-center gap-3"><Button variant="secondary" onClick={save}>Save notes</Button>{msg && <span className="text-xs text-fg-muted">{msg}</span>}</div>
      {error && <Alert>{error}</Alert>}
      {history.length > 0 && <ul className="text-xs text-fg-muted">{history.slice(0, 5).map((h, i) => <li key={i}>{new Date(h.at).toLocaleString()} · {h.summary}</li>)}</ul>}
    </div>
  );
}

export function BulkFind({ companies, canEdit }: { companies: { id: string; name: string }[]; canEdit: boolean }) {
  const [picked, setPicked] = useState<string[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (!canEdit || companies.length < 2) return null;
  async function go() {
    setError(null); setMsg(null);
    try {
      const r = await api<{ started: { company: string }[]; skipped: { reason: string }[] }>("/people/discover-bulk", { method: "POST", json: { company_ids: picked } });
      setMsg(`Started ${r.started.length}. ${r.skipped.length ? `Skipped ${r.skipped.length}: ${r.skipped[0].reason}. ` : ""}Each takes a minute or two; reload the list to see people as they arrive.`);
    } catch (e) { setError(e instanceof ApiError ? e.message : "Could not start."); }
  }
  return (
    <details className="mt-3 rounded-lg border border-border p-3 text-sm">
      <summary className="cursor-pointer font-medium">Find people at several companies at once</summary>
      <ul className="mt-2 grid gap-1 sm:grid-cols-2">{companies.slice(0, 40).map((c) => (
        <li key={c.id}><label className="flex items-center gap-2"><input type="checkbox" checked={picked.includes(c.id)} onChange={() => setPicked((p) => p.includes(c.id) ? p.filter((x) => x !== c.id) : p.length < 10 ? [...p, c.id] : p)} />{c.name}</label></li>
      ))}</ul>
      <p className="mt-2 text-xs text-fg-muted">Up to ten at a time. Each counts toward your daily AI limit, and the run stops cleanly when you reach it.</p>
      <div className="mt-2 flex items-center gap-3"><Button variant="secondary" disabled={picked.length === 0} onClick={go}>Find people at {picked.length} compan{picked.length === 1 ? "y" : "ies"}</Button>{msg && <span className="text-xs text-fg-muted">{msg}</span>}</div>
      {error && <Alert>{error}</Alert>}
    </details>
  );
}

"use client";

import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from "react";

import { Alert, Button, Card, Field, Spinner } from "@/components/ui";
import { api, ApiError, type KnowledgeItem } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const MAX_FILE_BYTES = 200_000;
const TEXT_EXTENSIONS = [".txt", ".md", ".csv", ".json"];
const KIND_LABEL: Record<KnowledgeItem["kind"], string> = { note: "Note", file: "File", url: "Web page" };

export default function KnowledgePage() {
  const { can } = useAuth();
  const canEdit = can("manage_intelligence");
  const [items, setItems] = useState<KnowledgeItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => setItems(await api<KnowledgeItem[]>("/knowledge")), []);
  useEffect(() => { load().catch(() => setError("Could not load your knowledge directory.")); }, [load]);

  const add = async (json: Record<string, unknown>, done: string, reset?: () => void) => {
    setBusy(true); setError(null); setNotice(null);
    try { await api("/knowledge", { method: "POST", json }); await load(); setNotice(done); reset?.(); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Could not save that."); }
    finally { setBusy(false); }
  };

  function addNote(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    add({ kind: "note", title: String(f.get("title") ?? "").trim() || null, content: String(f.get("content") ?? "") }, "Note saved.", () => form.reset());
  }

  function addUrl(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    add({ kind: "url", url: String(f.get("url") ?? "").trim() }, "Page read and saved.", () => form.reset());
  }

  async function addFile(e: ChangeEvent<HTMLInputElement>) {
    const input = e.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    input.value = "";
    if (!TEXT_EXTENSIONS.some((x) => file.name.toLowerCase().endsWith(x))) { setError("Only plain text files are supported here (.txt, .md, .csv, .json). Paste other material as a note."); return; }
    if (file.size > MAX_FILE_BYTES) { setError("That file is larger than 200 KB. Paste the relevant part as a note instead."); return; }
    await add({ kind: "file", filename: file.name, content: await file.text() }, `Saved ${file.name}.`);
  }

  async function remove(id: string) {
    setBusy(true); setError(null); setNotice(null);
    try { await api(`/knowledge/${id}`, { method: "DELETE" }); await load(); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Could not remove that."); }
    finally { setBusy(false); }
  }

  if (!items) return error ? <Alert>{error}</Alert> : <Spinner />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Knowledge</h1>
        <p className="mt-1 max-w-2xl text-sm text-fg-muted">
          Tell ProspectOS what it cannot read on your website: customers you win, pricing, how you sell, past deals. Saved material is used as context when drafting ideal customer profiles and market segments. Web pages are read only where the site&apos;s robots.txt allows it.
        </p>
      </div>
      {error && <Alert>{error}</Alert>}
      {notice && <Alert tone="info">{notice}</Alert>}

      {canEdit && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Add a note">
            <form onSubmit={addNote} className="space-y-3">
              <Field id="k-title" name="title" label="Title (optional)" maxLength={240} />
              <div>
                <label htmlFor="k-content" className="block text-sm font-medium">Text</label>
                <textarea id="k-content" name="content" rows={5} required className="mt-1.5 block w-full rounded-lg border border-border-strong bg-surface px-3 py-2 text-sm" />
              </div>
              <Button type="submit" disabled={busy}>Save note</Button>
            </form>
          </Card>
          <Card title="Add a public web page">
            <form onSubmit={addUrl} className="space-y-3">
              <Field id="k-url" name="url" type="url" label="Page address" placeholder="https://" required hint="Public pages only. Nothing behind a login is read." />
              <Button type="submit" disabled={busy}>{busy ? "Reading…" : "Read and save"}</Button>
            </form>
          </Card>
          <Card title="Add a text file">
            <p className="text-sm text-fg-muted">.txt, .md, .csv or .json, up to 200 KB. The text is stored; the file itself is not kept.</p>
            <input type="file" accept=".txt,.md,.csv,.json" onChange={addFile} disabled={busy} aria-label="Choose a text file" className="mt-3 block text-sm" />
          </Card>
        </div>
      )}

      {items.length === 0 ? <Card><p className="text-sm text-fg-muted">Nothing here yet.</p></Card> : (
        <ul className="space-y-3">
          {items.map((i) => (
            <li key={i.id}>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold">{i.title} <span className="ml-2 rounded-full bg-accent-soft px-2 py-0.5 text-xs font-normal text-accent-hover">{KIND_LABEL[i.kind]}</span></p>
                    <p className="text-xs text-fg-subtle">
                      {i.char_count.toLocaleString()} characters · added {new Date(i.created_at).toLocaleDateString()}
                      {i.source_url && <> · <a href={i.source_url} target="_blank" rel="noreferrer noopener" className="underline">{i.source_url}</a></>}
                      {i.source_name && ` · ${i.source_name}`}
                    </p>
                    <p className="mt-2 line-clamp-3 text-sm text-fg-muted">{i.preview}</p>
                  </div>
                  {canEdit && <Button variant="ghost" disabled={busy} onClick={() => remove(i.id)}>Remove</Button>}
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

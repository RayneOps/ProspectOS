"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, Spinner } from "@/components/ui";
import { api, ApiError, type Icp, type IcpContent, type IcpDetail, type ResearchRun } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const LIST_KEYS = ["industries", "company_sizes", "regions", "buyer_roles", "pain_points", "buying_triggers", "exclusions"] as const;
const LABEL: Record<(typeof LIST_KEYS)[number], string> = {
  industries: "Industries", company_sizes: "Company sizes", regions: "Regions", buyer_roles: "Buyer roles",
  pain_points: "Pain points", buying_triggers: "Buying triggers", exclusions: "Exclusions",
};
const lines = (t: string) => t.split("\n").map((s) => s.trim()).filter(Boolean);

function contentFrom(form: FormData): IcpContent {
  const c = { summary: String(form.get("summary") ?? "").trim() } as IcpContent;
  for (const k of LIST_KEYS) c[k] = lines(String(form.get(k) ?? ""));
  return c;
}

function ContentFields({ content }: { content?: IcpContent }) {
  return (
    <>
      <div>
        <label htmlFor="summary" className="block text-sm font-medium">Summary</label>
        <textarea id="summary" name="summary" rows={2} defaultValue={content?.summary ?? ""} className="mt-1.5 block w-full rounded-lg border border-border-strong bg-surface px-3 py-2 text-sm" />
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        {LIST_KEYS.map((k) => (
          <div key={k}>
            <label htmlFor={k} className="block text-sm font-medium">{LABEL[k]} (one per line)</label>
            <textarea id={k} name={k} rows={3} defaultValue={(content?.[k] ?? []).join("\n")} className="mt-1.5 block w-full rounded-lg border border-border-strong bg-surface px-3 py-2 text-sm" />
          </div>
        ))}
      </div>
    </>
  );
}

export default function IcpPage() {
  const { can } = useAuth();
  const canEdit = can("manage_intelligence");
  const [icps, setIcps] = useState<Icp[] | null>(null);
  const [open, setOpen] = useState<IcpDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [creating, setCreating] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => setIcps(await api<Icp[]>("/icps")), []);
  useEffect(() => { load().catch(() => setError("Could not load ICPs.")); }, [load]);

  const run = async (fn: () => Promise<unknown>, fail: string) => {
    setBusy(true); setError(null);
    try { await fn(); await load(); } catch (e) { setError(e instanceof ApiError ? e.message : fail); } finally { setBusy(false); }
  };
  // Drafting takes a minute or two, so it runs in the background and this page checks on it.
  async function generate() {
    setError(null); setNotice(null); setGenerating(true);
    try {
      let r = await api<ResearchRun>("/icps/generate", { method: "POST", json: {} });
      while (r.status === "queued" || r.status === "running") {
        await new Promise((res) => setTimeout(res, 3000));
        r = await api<ResearchRun>(`/research/runs/${r.id}`);
      }
      if (r.status === "succeeded") { await load(); setNotice(r.summary ?? "Draft created."); }
      else setError(r.error ?? "The draft could not be generated.");
    } catch (e) { setError(e instanceof ApiError ? e.message : "Could not generate an ICP."); }
    finally { setGenerating(false); }
  }
  const openIcp = (id: string) => run(async () => setOpen(await api<IcpDetail>(`/icps/${id}`)), "Could not open the ICP.");

  function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    run(async () => {
      await api("/icps", { method: "POST", json: { name: String(f.get("name") ?? ""), description: null, content: contentFrom(f) } });
      setCreating(false);
    }, "Could not create the ICP.");
  }

  function saveVersion(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!open) return;
    const f = new FormData(e.currentTarget);
    run(async () => {
      await api(`/icps/${open.id}/versions`, { method: "POST", json: { content: contentFrom(f), rationale: String(f.get("rationale") ?? "").trim() || null } });
      setOpen(await api<IcpDetail>(`/icps/${open.id}`));
    }, "Could not save a new version.");
  }

  const setStatus = (id: string, status: Icp["status"]) =>
    run(async () => { await api(`/icps/${id}/status`, { method: "POST", json: { status } }); if (open?.id === id) setOpen(await api<IcpDetail>(`/icps/${id}`)); }, "Could not change the status.");

  if (!icps) return error ? <Alert>{error}</Alert> : <Spinner />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Ideal customer profiles</h1>
          <p className="mt-1 text-sm text-fg-muted">Write one yourself or generate a draft from your business profile. Edits create a new version; old versions are kept.</p>
        </div>
        {canEdit && (
          <div className="flex gap-3">
            <Button variant="secondary" onClick={generate} disabled={busy || generating}>{generating ? "Drafting…" : "Generate draft"}</Button>
            <Button onClick={() => setCreating((v) => !v)}>{creating ? "Cancel" : "Write one"}</Button>
          </div>
        )}
      </div>
      {error && <Alert>{error}</Alert>}
      {generating && <Alert tone="info">Drafting an ICP from your profile, website findings and knowledge. This usually takes one to two minutes; you can keep this page open.</Alert>}
      {notice && <Alert tone="info">{notice}</Alert>}

      {creating && (
        <Card title="New ICP">
          <form onSubmit={create} className="space-y-4">
            <Field id="icp-name" name="name" label="Name" required maxLength={200} />
            <ContentFields />
            <Button type="submit" disabled={busy}>Create</Button>
          </form>
        </Card>
      )}

      {icps.length === 0 && !creating && <Card><p className="text-sm text-fg-muted">No ICPs yet.</p></Card>}
      <ul className="space-y-3">
        {icps.map((i) => (
          <li key={i.id}>
            <Card>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-semibold">{i.name} <span className="ml-2 rounded-full bg-accent-soft px-2 py-0.5 text-xs font-normal text-accent-hover">{i.status}</span></p>
                  <p className="text-xs text-fg-subtle">Version {i.current_version_number}</p>
                </div>
                <Button variant="secondary" onClick={() => (open?.id === i.id ? setOpen(null) : openIcp(i.id))}>{open?.id === i.id ? "Close" : "Open"}</Button>
              </div>
              {i.current?.content.summary && <p className="mt-3 text-sm text-fg-muted">{i.current.content.summary}</p>}
              {open?.id === i.id && (
                <div className="mt-5 space-y-5 border-t border-border pt-5">
                  {open.current?.rationale && <Alert tone="info">Why this was suggested: {open.current.rationale}</Alert>}
                  {canEdit ? (
                    <form onSubmit={saveVersion} className="space-y-4" key={open.current_version_number}>
                      <ContentFields content={open.current?.content} />
                      <div>
                        <label htmlFor="rationale" className="block text-sm font-medium">What changed (optional)</label>
                        <input id="rationale" name="rationale" className="mt-1.5 block min-h-10 w-full rounded-lg border border-border-strong bg-surface px-3 text-sm" />
                      </div>
                      <div className="flex flex-wrap gap-3">
                        <Button type="submit" disabled={busy}>Save as new version</Button>
                        <Button type="button" variant="secondary" disabled={busy || open.status === "active"} onClick={() => setStatus(open.id, "active")}>Mark active</Button>
                        <Button type="button" variant="ghost" disabled={busy || open.status === "archived"} onClick={() => setStatus(open.id, "archived")}>Archive</Button>
                      </div>
                    </form>
                  ) : <p className="text-sm text-fg-muted">Your role can view ICPs but not change them.</p>}
                  <div>
                    <h3 className="text-sm font-semibold">Version history</h3>
                    <ul className="mt-2 space-y-1 text-sm text-fg-muted">
                      {open.versions.map((v) => (
                        <li key={v.version_number}>v{v.version_number} · {new Date(v.created_at).toLocaleString()}{v.rationale ? ` · ${v.rationale}` : ""}{v.evidence_finding_ids.length ? ` · cites ${v.evidence_finding_ids.length} website finding(s)` : ""}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
            </Card>
          </li>
        ))}
      </ul>
    </div>
  );
}

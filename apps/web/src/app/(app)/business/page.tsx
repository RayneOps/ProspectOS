"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import { Alert, Button, Card, Field, Spinner } from "@/components/ui";
import { api, ApiError, type BusinessProfile, type ResearchRun, type ResearchRunDetail } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const LIST_FIELDS = ["products", "services", "target_markets", "differentiators"] as const;
const LABELS: Record<string, string> = {
  products: "Products", services: "Services", target_markets: "Target markets", differentiators: "Differentiators",
  offering: "Offering", audience: "Audience", value_proposition: "Value proposition", differentiator: "Differentiator", market: "Market", other: "Other",
};
const FIELD_NAMES: Record<string, string> = {
  ...LABELS, description: "Description", industry: "Industry", value_proposition: "Value proposition", country: "Country",
};
const ORIGIN = { found_on_site: "Found on your website", ai_summary: "AI summary of your pages", edited_by_you: "Edited by you" } as const;
const toLines = (list: string[]) => list.join("\n");
const fromLines = (text: string) => text.split("\n").map((s) => s.trim()).filter(Boolean);

export default function BusinessPage() {
  const { can } = useAuth();
  const canEdit = can("manage_intelligence");
  const [profile, setProfile] = useState<BusinessProfile | null | undefined>(undefined);
  const [run, setRun] = useState<ResearchRun | null>(null);
  const [detail, setDetail] = useState<ResearchRunDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const load = useCallback(async () => {
    const data = await api<{ profile: BusinessProfile | null; latest_run: ResearchRun | null }>("/business/profile");
    setProfile(data.profile);
    setRun(data.latest_run);
    if (data.latest_run && (data.latest_run.status === "succeeded" || data.latest_run.status === "failed")) {
      setDetail(await api<ResearchRunDetail>(`/research/runs/${data.latest_run.id}`));
    }
    return data;
  }, []);

  useEffect(() => {
    load().catch(() => setError("Could not load your business profile."));
  }, [load]);

  // Poll while an analysis is running.
  useEffect(() => {
    if (run?.status !== "queued" && run?.status !== "running") return;
    timer.current = setTimeout(() => load().catch(() => setError("Lost contact with the server.")), 2500);
    return () => { if (timer.current) clearTimeout(timer.current); };
  }, [run, load]);

  async function analyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true); setError(null); setNotice(null); setDetail(null);
    try {
      await api("/business/analyze", { method: "POST", json: { website_url: String(form.get("website_url") ?? ""), company_name: String(form.get("company_name") ?? "").trim() || null } });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not start the analysis.");
    } finally { setBusy(false); }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profile) return;
    const f = new FormData(event.currentTarget);
    const text = (k: string) => String(f.get(k) ?? "").trim() || null;
    const body: Record<string, unknown> = {
      company_name: text("company_name") ?? profile.company_name, description: text("description"), industry: text("industry"),
      value_proposition: text("value_proposition"), country: text("country"), employee_range: text("employee_range"),
    };
    for (const k of LIST_FIELDS) body[k] = fromLines(String(f.get(k) ?? ""));
    setBusy(true); setError(null); setNotice(null);
    try {
      setProfile(await api<BusinessProfile>(`/business/profile/${profile.id}`, { method: "PATCH", json: body }));
      setNotice("Saved.");
    } catch (e) { setError(e instanceof ApiError ? e.message : "Could not save."); } finally { setBusy(false); }
  }

  // Accepting a list suggestion adds to what is there; accepting a single value replaces it.
  async function useSuggestion(field: string) {
    if (!profile) return;
    const { value } = profile.suggestions[field];
    const current = profile[field as keyof BusinessProfile];
    const next = Array.isArray(value) && Array.isArray(current) ? [...new Set([...current, ...value])] : value;
    setBusy(true); setError(null); setNotice(null);
    try {
      setProfile(await api<BusinessProfile>(`/business/profile/${profile.id}`, { method: "PATCH", json: { [field]: next } }));
      setNotice(`${FIELD_NAMES[field]} updated.`);
    } catch (e) { setError(e instanceof ApiError ? e.message : "Could not save."); } finally { setBusy(false); }
  }

  async function dismissSuggestion(field: string) {
    if (!profile) return;
    setBusy(true); setError(null); setNotice(null);
    try { setProfile(await api<BusinessProfile>(`/business/profile/${profile.id}/suggestions/${field}`, { method: "DELETE" })); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Could not dismiss."); } finally { setBusy(false); }
  }

  async function confirm() {
    if (!profile) return;
    setBusy(true); setError(null);
    try { setProfile(await api<BusinessProfile>(`/business/profile/${profile.id}/confirm`, { method: "POST" })); setNotice("Profile confirmed."); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Could not confirm."); } finally { setBusy(false); }
  }

  if (profile === undefined) return <Spinner />;
  const running = run?.status === "queued" || run?.status === "running";
  const origin = (field: string) => {
    const status = profile?.field_status[field];
    if (!status) return undefined;
    const quote = profile?.field_quotes[field];
    return quote ? `${ORIGIN[status]}: “${quote}”` : ORIGIN[status];
  };
  const suggestions = Object.entries(profile?.suggestions ?? {});

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Business profile</h1>
        <p className="mt-1 text-sm text-fg-muted">ProspectOS reads your website and builds a profile you can check and edit. Each field shows where it came from; anything it could not find on your pages is only suggested.</p>
      </div>
      {error && <Alert>{error}</Alert>}
      {notice && <Alert tone="info">{notice}</Alert>}

      {canEdit && (
        <Card title={profile ? "Analyse again" : "Add your website"}>
          <form onSubmit={analyze} className="grid gap-4 sm:grid-cols-[2fr_1fr_auto] sm:items-end">
            <Field id="website_url" name="website_url" label="Website" placeholder="example.com" defaultValue={profile?.website_url ?? ""} required />
            <Field id="company_name" name="company_name" label="Company name (optional)" defaultValue={profile?.company_name ?? ""} />
            <Button type="submit" disabled={busy || running}>{running ? "Analysing…" : "Analyse"}</Button>
          </form>
          <p className="mt-3 text-xs text-fg-subtle">Reads your home page and up to three related pages on the same site. Re-running never overwrites fields you edited or a profile you confirmed; changes are offered as suggestions.</p>
        </Card>
      )}

      {running && <Card><Spinner label="Reading your website. This usually takes under a minute." /></Card>}
      {run?.status === "failed" && <Alert>Analysis failed: {run.error ?? "unknown error"}</Alert>}
      {run?.status === "succeeded" && run.summary && <Alert tone={profile?.analysis_mode === "metadata_only" ? "warn" : "info"}>{run.summary}</Alert>}

      {profile && suggestions.length > 0 && (
        <Card title="Suggestions to check">
          <ul className="space-y-4">
            {suggestions.map(([field, s]) => (
              <li key={field} className="flex flex-col gap-2 text-sm sm:flex-row sm:items-start sm:justify-between sm:gap-4">
                <div>
                  <p className="font-medium text-fg">{FIELD_NAMES[field]}</p>
                  <p>{Array.isArray(s.value) ? s.value.join(", ") : s.value}</p>
                  <p className={`mt-1 text-xs ${s.found_on_site ? "text-fg-subtle" : "text-warn"}`}>
                    {s.found_on_site ? "From your pages" : "Not found on your pages, so check it before using it"}
                    {s.quote ? `: “${s.quote}”` : ""}
                  </p>
                </div>
                {canEdit && (
                  <div className="flex shrink-0 gap-2">
                    <Button type="button" variant="secondary" disabled={busy} onClick={() => useSuggestion(field)} aria-label={`Use suggested ${FIELD_NAMES[field]}`}>Use</Button>
                    <Button type="button" variant="ghost" disabled={busy} onClick={() => dismissSuggestion(field)} aria-label={`Dismiss suggested ${FIELD_NAMES[field]}`}>Dismiss</Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </Card>
      )}

      {profile && (
        <Card title="Profile" action={<span className="rounded-full bg-accent-soft px-2.5 py-0.5 text-xs text-accent-hover">{profile.status}{profile.status !== "draft" && ` · confidence ${Math.round(profile.confidence * 100)}%`}</span>}>
          <form onSubmit={save} className="space-y-4" key={profile.updated_at}>
            <Field id="p-name" name="company_name" label="Company name" defaultValue={profile.company_name} disabled={!canEdit} required />
            <Area id="p-desc" name="description" label="Description" hint={origin("description")} defaultValue={profile.description ?? ""} disabled={!canEdit} />
            <div className="grid gap-4 sm:grid-cols-3">
              <Field id="p-ind" name="industry" label="Industry" hint={origin("industry")} defaultValue={profile.industry ?? ""} disabled={!canEdit} />
              <Field id="p-ctry" name="country" label="Country" hint={origin("country")} defaultValue={profile.country ?? ""} disabled={!canEdit} />
              <Field id="p-emp" name="employee_range" label="Company size" hint={origin("employee_range")} defaultValue={profile.employee_range ?? ""} disabled={!canEdit} />
            </div>
            <Area id="p-vp" name="value_proposition" label="Value proposition" hint={origin("value_proposition")} defaultValue={profile.value_proposition ?? ""} disabled={!canEdit} />
            <div className="grid gap-4 sm:grid-cols-2">
              {LIST_FIELDS.map((k) => (
                <Area key={k} id={`p-${k}`} name={k} hint={origin(k)} label={`${LABELS[k]} (one per line)`} defaultValue={toLines(profile[k])} disabled={!canEdit} />
              ))}
            </div>
            {canEdit && (
              <div className="flex gap-3">
                <Button type="submit" disabled={busy}>Save changes</Button>
                <Button type="button" variant="secondary" disabled={busy || profile.status === "confirmed"} onClick={confirm}>{profile.status === "confirmed" ? "Confirmed" : "Confirm profile"}</Button>
                {profile.status === "confirmed" && profile.confirmed_at && <span className="self-center text-xs text-fg-subtle">Confirmed {new Date(profile.confirmed_at).toLocaleDateString()}</span>}
                {profile.status === "confirmed" && <Link href="/icps" className="self-center text-sm font-medium text-accent hover:underline">Next: ideal customer profiles →</Link>}
              </div>
            )}
          </form>
        </Card>
      )}

      {detail && detail.findings.length > 0 && (
        <Card title="What we found, and where">
          <ul className="space-y-4">
            {detail.findings.map((f) => {
              const source = detail.sources.find((s) => s.id === f.source_id);
              return (
                <li key={f.id} className="text-sm">
                  <p><span className="mr-2 rounded bg-bg px-1.5 py-0.5 text-xs text-fg-subtle">{LABELS[f.category] ?? f.category}</span>{f.statement}</p>
                  {f.evidence && !f.is_inference ? (
                    <p className="mt-1 border-l-2 border-accent pl-3 text-fg-muted">“{f.evidence}” {source && <a href={source.url} target="_blank" rel="noreferrer" className="text-accent underline underline-offset-4">{source.publisher}</a>}</p>
                  ) : (
                    <p className="mt-1 text-xs text-warn">Inference: no matching quote was found on the pages, so check this one.</p>
                  )}
                </li>
              );
            })}
          </ul>
        </Card>
      )}

      {detail && detail.sources.length > 0 && (
        <Card title="Pages read">
          <ul className="space-y-1 text-sm">
            {detail.sources.map((s) => <li key={s.id}><a href={s.url} target="_blank" rel="noreferrer" className="text-accent underline underline-offset-4">{s.title ?? s.url}</a></li>)}
          </ul>
        </Card>
      )}
      {!canEdit && <p className="text-sm text-fg-muted">Your role can view the business profile but not change it.</p>}
    </div>
  );
}

function Area({ id, label, hint, ...props }: React.TextareaHTMLAttributes<HTMLTextAreaElement> & { id: string; label: string; hint?: string }) {
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-medium text-fg">{label}</label>
      <textarea id={id} rows={3} aria-describedby={hint ? `${id}-hint` : undefined} {...props} className="mt-1.5 block w-full rounded-lg border border-border-strong bg-surface px-3 py-2 text-sm text-fg disabled:bg-bg" />
      {hint && <p id={`${id}-hint`} className="mt-1 text-xs text-fg-subtle">{hint}</p>}
    </div>
  );
}

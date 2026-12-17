"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Alert, Button, Card, EmptyState, PageHeader, Spinner, StatusPill } from "@/components/ui";
import { api, ApiError, type Approval } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const TONE = { pending: "approval", approved: "ok", changes_requested: "bad", withdrawn: "neutral" } as const;

export default function ReviewsPage() {
  const { can } = useAuth();
  const canAct = can("manage_outreach");
  const [items, setItems] = useState<Approval[] | null>(null);
  const [note, setNote] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => api<Approval[]>("/approvals").then(setItems).catch(() => setError("Could not load reviews.")), []);
  useEffect(() => { load(); }, [load]);

  async function respond(a: Approval, decision: "approved" | "changes_requested") {
    setError(null);
    try { await api(`/approvals/${a.id}/respond`, { method: "POST", json: { decision, response: note[a.id] || null } }); await load(); }
    catch (e) { setError(e instanceof ApiError ? e.message : "Could not record that."); }
  }
  async function withdraw(a: Approval) { await api(`/approvals/${a.id}/withdraw`, { method: "POST" }).then(load).catch(() => setError("Could not withdraw.")); }

  if (!items) return error ? <Alert>{error}</Alert> : <Spinner />;
  return (
    <div className="space-y-6">
      <PageHeader title="Reviews" description="Ask a colleague or a client to approve a draft or an opportunity before you rely on it. Reviewers need Member access. Approving a draft only marks it approved, and nothing is sent." />
      {error && <Alert>{error}</Alert>}
      {items.length === 0 && <EmptyState title="No review requests yet">Open a draft and choose “Ask for a review” to start one.</EmptyState>}
      <ul className="space-y-3">
        {items.map((a) => (
          <li key={a.id}>
            <Card title={a.title} action={<StatusPill tone={TONE[a.status]}>{a.status.replace("_", " ")}</StatusPill>}>
              <p className="text-sm text-fg-muted">Asked by {a.requested_by ?? "someone"}{a.reviewer ? ` · for ${a.reviewer}` : ""} · {new Date(a.created_at).toLocaleString()}</p>
              {a.message && <p className="mt-2 text-sm">“{a.message}”</p>}
              {a.response && <p className="mt-2 text-sm text-fg-muted">Reply: {a.response}</p>}
              <Link href={a.target_type === "draft" ? "/drafts" : "/opportunities"} className="mt-2 inline-block text-sm text-accent underline underline-offset-4">Open the {a.target_type}</Link>
              {a.status === "pending" && canAct && (
                <div className="mt-3 space-y-2">
                  <input aria-label="Your reply" placeholder="Optional reply" maxLength={1000} className="min-h-10 w-full rounded-lg border border-border-strong bg-surface px-2 text-sm" value={note[a.id] ?? ""} onChange={(e) => setNote({ ...note, [a.id]: e.target.value })} />
                  <div className="flex gap-2">
                    <Button onClick={() => respond(a, "approved")}>Approve</Button>
                    <Button variant="secondary" onClick={() => respond(a, "changes_requested")}>Ask for changes</Button>
                    <Button variant="ghost" onClick={() => withdraw(a)}>Withdraw</Button>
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

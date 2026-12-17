"use client";

import { useEffect, useState } from "react";

import { Alert, EmptyState, PageHeader, Spinner } from "@/components/ui";
import { api, type ActivityItem } from "@/lib/api";

export default function ActivityPage() {
  const [items, setItems] = useState<ActivityItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api<{ items: ActivityItem[] }>("/activity?limit=100").then((d) => setItems(d.items)).catch(() => setError("Could not load activity.")); }, []);
  if (!items) return error ? <Alert>{error}</Alert> : <Spinner />;
  return (
    <div className="space-y-6">
      <PageHeader title="Activity" description="What happened in this workspace, newest first: research runs, decisions, review requests, pipeline changes and notes. It lists recorded events only." />
      {items.length === 0 && <EmptyState title="Nothing has happened yet">Activity appears here as you and your team work.</EmptyState>}
      <ol className="divide-y divide-border rounded-xl border border-border bg-surface">
        {items.map((i, n) => (
          <li key={n} className="flex flex-wrap items-baseline gap-x-4 gap-y-1 px-4 py-3 text-sm">
            <time className="w-44 shrink-0 text-xs text-fg-muted" dateTime={i.at}>{new Date(i.at).toLocaleString()}</time>
            <span className="min-w-0 flex-1">{i.summary}</span>
            <span className="text-xs text-fg-subtle">{i.who ?? "system"}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

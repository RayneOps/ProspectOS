"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Card } from "@/components/ui";
import { api, type BusinessProfile, type ResearchRun } from "@/lib/api";
import { useAuth } from "@/lib/auth";

// Honest status of each foundation. Update when a workflow ships; "available" requires a working screen.
const FOUNDATIONS = [
  { n: 1, name: "Website Intelligence", status: "available", href: "/business", blurb: "Read your website into an editable business profile with evidence." },
  { n: 2, name: "Market & Competitor Intelligence", status: "available", href: "/market", blurb: "Summarise competitors from their own sites and review segment hypotheses." },
  { n: 3, name: "ICP Generation", status: "available", href: "/icps", blurb: "Write or generate ideal customer profiles with version history." },
  { n: 4, name: "Prospect Discovery", status: "available", href: "/prospects", blurb: "Add companies, find public contacts, build lead lists. Nothing is invented." },
  { n: 5, name: "Qualification & Enrichment", status: "planned", blurb: "Verify, enrich and score with the reasoning shown." },
  { n: 6, name: "Personalised Engagement", status: "planned", blurb: "Draft outreach you approve before anything is sent." },
  { n: 7, name: "Reply Intelligence", status: "planned", blurb: "Classify replies and suggest next steps." },
  { n: 8, name: "Meeting Conversion", status: "planned", blurb: "Prepare meetings and capture outcomes." },
  { n: 9, name: "Performance Optimisation", status: "available", href: "/performance", blurb: "Funnel counts, usage and next steps backed by your own data." },
] as const;

export default function DashboardPage() {
  const { state } = useAuth();
  const [profile, setProfile] = useState<BusinessProfile | null | undefined>(undefined);
  const [run, setRun] = useState<ResearchRun | null>(null);

  useEffect(() => {
    api<{ profile: BusinessProfile | null; latest_run: ResearchRun | null }>("/business/profile")
      .then((d) => { setProfile(d.profile); setRun(d.latest_run); })
      .catch(() => setProfile(null));
  }, []);

  if (state.status !== "authenticated") return null;
  const first = state.me.user.full_name.split(" ")[0];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Welcome, {first}</h1>
        <p className="mt-1 text-sm text-fg-muted">ProspectOS is in development. This is what works today.</p>
      </div>

      <Card title="Get started">
        {profile === undefined ? (
          <p className="text-sm text-fg-muted">Loading…</p>
        ) : profile ? (
          <p className="text-sm text-fg-muted">
            Business profile for <strong className="text-fg">{profile.company_name}</strong> is {profile.status}
            {run?.status === "running" || run?.status === "queued" ? " (analysis running)" : ""}.{" "}
            <Link href="/business" className="font-medium text-accent underline underline-offset-4">Open it</Link>
          </p>
        ) : (
          <p className="text-sm text-fg-muted">
            Start by adding your website so ProspectOS can learn your business.{" "}
            <Link href="/business" className="font-medium text-accent underline underline-offset-4">Add your website</Link>
          </p>
        )}
      </Card>

      <Card title="The nine foundations">
        <ol className="grid gap-3 sm:grid-cols-2">
          {FOUNDATIONS.map((f) => (
            <li key={f.n} className="rounded-lg border border-border p-4">
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-semibold text-fg">{f.n}. {f.name}</p>
                <span className={`rounded-full px-2 py-0.5 text-xs ${f.status === "available" ? "bg-accent-soft text-accent-hover" : "bg-bg text-fg-subtle"}`}>
                  {f.status === "available" ? "Available" : "Not built yet"}
                </span>
              </div>
              <p className="mt-1.5 text-sm text-fg-muted">{f.blurb}</p>
              {"href" in f && <Link href={f.href} className="mt-2 inline-block text-sm font-medium text-accent underline underline-offset-4">Open</Link>}
            </li>
          ))}
        </ol>
      </Card>
    </div>
  );
}

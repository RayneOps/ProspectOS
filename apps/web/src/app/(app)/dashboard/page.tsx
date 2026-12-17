"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Card, PageHeader, Spinner, StatusPill } from "@/components/ui";
import { api, type BusinessProfile, type Icp, type WorkspaceReport } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Step = { n: number; title: string; body: string; href: string; done: boolean; detail: string };

export default function DashboardPage() {
  const { state } = useAuth();
  const [profile, setProfile] = useState<BusinessProfile | null | undefined>(undefined);
  const [icps, setIcps] = useState<Icp[] | null>(null);
  const [report, setReport] = useState<WorkspaceReport | null>(null);

  useEffect(() => {
    api<{ profile: BusinessProfile | null }>("/business/profile").then((d) => setProfile(d.profile)).catch(() => setProfile(null));
    api<Icp[]>("/icps").then(setIcps).catch(() => setIcps([]));
    api<WorkspaceReport>("/pipeline/report/summary").then(setReport).catch(() => undefined);
  }, []);

  if (state.status !== "authenticated") return null;
  if (profile === undefined || icps === null || report === null) return <Spinner />;
  const first = state.me.user.full_name.split(" ")[0];
  const r = report.records;
  const inPipeline = Object.values(report.pipeline).reduce((a, b) => a + b, 0);
  const activeIcps = icps.filter((i) => i.status === "active").length;

  const steps: Step[] = [
    { n: 1, title: "Describe your business", href: "/business", done: profile?.status === "confirmed",
      body: "Add your website, review the profile ProspectOS drafts, and confirm it.", detail: profile ? `Profile is ${profile.status}.` : "Not started." },
    { n: 2, title: "Approve an ICP", href: "/icps", done: activeIcps > 0,
      body: "Generate or write ideal customer profiles, then mark the ones you want to work as active.", detail: `${activeIcps} active of ${icps.length}.` },
    { n: 3, title: "Add companies", href: "/discovery", done: r.companies > 0,
      body: "Import a CSV or read a company’s own website. Each company keeps its source.", detail: `${r.companies} compan${r.companies === 1 ? "y" : "ies"}.` },
    { n: 4, title: "Find the right people", href: "/people", done: r.people > 0,
      body: "Discover named decision-makers and check how each email is labelled.", detail: `${r.people} ${r.people === 1 ? "person" : "people"}.` },
    { n: 5, title: "Assess opportunities", href: "/opportunities", done: r.assessments > 0,
      body: "See fit, need, signals, likelihood and confidence with the evidence beside each.", detail: `${r.assessments} assessment${r.assessments === 1 ? "" : "s"}.` },
    { n: 6, title: "Prepare outreach", href: "/drafts", done: r.drafts > 0,
      body: "Edit and approve drafts. Nothing is ever sent for you.", detail: `${r.drafts} draft${r.drafts === 1 ? "" : "s"}, ${r.drafts_approved} approved.` },
    { n: 7, title: "Track the pipeline", href: "/pipeline", done: inPipeline > 0,
      body: "Record owners, next actions and follow-up dates as you act.", detail: `${inPipeline} item${inPipeline === 1 ? "" : "s"}.` },
  ];
  const next = steps.find((s) => !s.done);

  return (
    <div className="space-y-6">
      <PageHeader title={`Welcome, ${first}`} description={`You are working in ${state.me.workspace.name}. Figures below count records in this workspace only.`} />

      {next ? (
        <section className="hero-glow rounded-2xl p-6 text-white">
          <p className="text-xs uppercase tracking-wider text-white/60">Your next step</p>
          <h2 className="mt-1 text-xl font-semibold">{next.title}</h2>
          <p className="mt-1 max-w-xl text-sm text-white/75">{next.body}</p>
          <Link href={next.href} className="mt-4 inline-block rounded-[10px] bg-white px-5 py-2.5 text-sm font-medium text-navy hover:bg-white/90">Continue</Link>
        </section>
      ) : (
        <Card title="You have been through the whole workflow">
          <p className="text-sm text-fg-muted">Ask the <Link href="/assistant" className="font-medium text-accent underline underline-offset-4">assistant</Link> what to do next, or review your <Link href="/reports" className="font-medium text-accent underline underline-offset-4">reports</Link>.</p>
        </Card>
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[["Companies", r.companies], ["People", r.people], ["Assessments", r.assessments], ["Drafts", r.drafts]].map(([label, n]) => (
          <div key={label as string} className="rounded-xl border border-border bg-surface p-4">
            <p className="text-sm text-fg-muted">{label}</p>
            <p className="mt-1 font-[family-name:var(--font-grotesk)] text-3xl font-semibold">{n}</p>
          </div>
        ))}
      </div>

      <Card title="Your workflow">
        <ol className="divide-y divide-border">
          {steps.map((s) => (
            <li key={s.n} className="flex flex-wrap items-center gap-4 py-3">
              <span className={`flex size-8 shrink-0 items-center justify-center rounded-full text-sm font-semibold ${s.done ? "bg-ok-soft text-ok" : "bg-accent-soft text-accent-hover"}`}>{s.done ? "✓" : s.n}</span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium">{s.title}</p>
                <p className="text-sm text-fg-muted">{s.body}</p>
              </div>
              <StatusPill tone={s.done ? "ok" : "neutral"}>{s.detail}</StatusPill>
              <Link href={s.href} className="text-sm font-medium text-accent underline underline-offset-4">{s.done ? "Open" : "Start"}</Link>
            </li>
          ))}
        </ol>
      </Card>
    </div>
  );
}

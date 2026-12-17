import Link from "next/link";

import { RedirectIfSignedIn } from "@/components/redirect-if-signed-in";

const STEPS = [
  { n: "1", title: "Understand your business", body: "Paste your website. ProspectOS reads it, drafts your profile and offer, and shows where each statement came from. You edit and approve it." },
  { n: "2", title: "Define who to target", body: "Generate ideal customer profiles for your markets, edit them, and approve the ones you want to work." },
  { n: "3", title: "Find real companies", body: "Import a list or read a company's own public website. Every company keeps its source, and nothing is invented." },
  { n: "4", title: "Find the right people", body: "Named decision-makers with the page they came from, and an honest label on every email: verified, publicly listed, unverified or unknown." },
  { n: "5", title: "See if they are worth pursuing", body: "Fit, need, buying signals, likelihood and data confidence are scored separately, with quotes beside each claim and the unknowns spelled out." },
  { n: "6", title: "Prepare outreach, stay in control", body: "Editable email, LinkedIn and WhatsApp drafts that explain why they say what they say. ProspectOS never sends them. You decide." },
];
const PRINCIPLES = [
  { title: "Evidence or it doesn’t appear", body: "A claim shows a quote and a link, or it is labelled as an inference or unknown. Unsupported AI output is dropped, not softened." },
  { title: "No automatic sending", body: "Drafts only. There is no send button, no sequences and no autonomous conversations." },
  { title: "Your clients stay separate", body: "Agencies get a workspace per client. People you invite see only the workspaces you assign to them." },
  { title: "Honest about coverage", body: "We list the official sources we researched in each country and say plainly which are not connected. We do not claim full coverage anywhere." },
];
const COUNTRIES = ["Nigeria", "Rwanda", "Kenya", "South Africa", "Egypt", "Morocco (next)"];

export default function Landing() {
  return (
    <div className="bg-bg text-fg">
      <RedirectIfSignedIn />
      <header className="hero-glow text-white">
        <nav aria-label="Primary" className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
          <Link href="/" className="font-[family-name:var(--font-grotesk)] text-lg font-semibold">ProspectOS</Link>
          <div className="flex items-center gap-2 text-sm">
            <a href="#how" className="hidden rounded-lg px-3 py-2 text-white/75 hover:text-white sm:block">How it works</a>
            <a href="#trust" className="hidden rounded-lg px-3 py-2 text-white/75 hover:text-white sm:block">Why trust it</a>
            <Link href="/login" className="rounded-[10px] px-3 py-2 text-white/90 hover:text-white">Sign in</Link>
            <Link href="/register" className="rounded-[10px] bg-white px-4 py-2 font-medium text-navy hover:bg-white/90">Create account</Link>
          </div>
        </nav>
        <div className="mx-auto max-w-6xl px-6 pb-24 pt-16 sm:pt-24">
          <p className="inline-block rounded-full border border-white/20 px-3 py-1 text-xs text-white/80">Private beta · built for African and global B2B teams</p>
          <h1 className="mt-6 max-w-3xl text-4xl font-semibold leading-tight tracking-tight sm:text-6xl">Know which companies are worth pursuing, and exactly why.</h1>
          <p className="mt-6 max-w-2xl text-lg text-white/75">
            ProspectOS turns your website into a clear picture of who you sell to, finds real companies and decision-makers, shows the evidence behind every claim, and helps you prepare outreach you stay in control of.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/register" className="rounded-[10px] bg-accent px-6 py-3 font-medium text-white hover:bg-accent-hover">Create your account</Link>
            <Link href="/login" className="rounded-[10px] border border-white/25 px-6 py-3 font-medium text-white hover:bg-white/10">Sign in</Link>
          </div>
          <p className="mt-4 text-sm text-white/60">New accounts join a short approval queue while we are in beta.</p>
        </div>
      </header>

      <main>
        <section id="how" className="mx-auto max-w-6xl px-6 py-20">
          <h2 className="text-3xl font-semibold tracking-tight">From your website to a prospect you can act on</h2>
          <p className="mt-3 max-w-2xl text-fg-muted">One workflow, six steps. Each step builds on the last and each result can be inspected.</p>
          <ol className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {STEPS.map((s) => (
              <li key={s.n} className="rounded-2xl border border-border bg-surface p-6 shadow-[0_1px_2px_rgba(11,16,32,0.04)]">
                <span className="flex size-9 items-center justify-center rounded-full bg-accent-soft font-[family-name:var(--font-grotesk)] font-semibold text-accent-hover">{s.n}</span>
                <h3 className="mt-4 text-lg font-semibold">{s.title}</h3>
                <p className="mt-2 text-sm leading-6 text-fg-muted">{s.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="trust" className="bg-navy text-white">
          <div className="mx-auto max-w-6xl px-6 py-20">
            <h2 className="text-3xl font-semibold tracking-tight">Built so you can trust what you read</h2>
            <div className="mt-10 grid gap-6 sm:grid-cols-2">
              {PRINCIPLES.map((p) => (
                <div key={p.title} className="rounded-2xl border border-white/10 bg-white/5 p-6">
                  <h3 className="text-lg font-semibold text-teal">{p.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-white/75">{p.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-6 py-20">
          <div className="grid gap-10 lg:grid-cols-2 lg:items-center">
            <div>
              <h2 className="text-3xl font-semibold tracking-tight">Africa is a first-class market</h2>
              <p className="mt-3 text-fg-muted">
                Company data is thin in many African markets, so we do not pretend otherwise. For each priority country ProspectOS lists the official registries we researched, what they allow, and what is and is not connected, and it reports what your workspace actually holds.
              </p>
              <div className="mt-6 flex flex-wrap gap-2">
                {COUNTRIES.map((c) => <span key={c} className="rounded-full border border-border-strong bg-surface px-3 py-1 text-sm">{c}</span>)}
              </div>
            </div>
            <div className="rounded-2xl border border-border bg-surface p-6">
              <p className="text-sm font-medium">For businesses and agencies</p>
              <ul className="mt-3 space-y-2 text-sm text-fg-muted">
                <li>Self-serve workspace for your own prospecting.</li>
                <li>One workspace per client, with separate profiles, ICPs, prospects and reports.</li>
                <li>Owner, Admin, Member and Viewer roles, with Members and Viewers limited to assigned workspaces.</li>
                <li>A light pipeline with owners, next actions and a history of every change.</li>
                <li>Export your workspace data, or delete a client workspace, whenever you need to.</li>
              </ul>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-6 pb-24">
          <div className="hero-glow rounded-3xl px-8 py-14 text-center text-white">
            <h2 className="text-3xl font-semibold tracking-tight">See it with your own business</h2>
            <p className="mx-auto mt-3 max-w-xl text-white/75">Create an account, add your website, and review your first profile in minutes. Nothing is sent to anyone on your behalf.</p>
            <Link href="/register" className="mt-6 inline-block rounded-[10px] bg-white px-6 py-3 font-medium text-navy hover:bg-white/90">Create your account</Link>
          </div>
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-6 text-sm text-fg-muted">
          <span>ProspectOS by RayneOps · private beta</span>
          <span>Public business information can still be personal data. Review the rules in your market before you contact anyone.</span>
        </div>
      </footer>
    </div>
  );
}

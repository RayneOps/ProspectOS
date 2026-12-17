"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { Alert, Button, Spinner } from "@/components/ui";
import { api, type Workspace } from "@/lib/api";
import { useAuth } from "@/lib/auth";

// Only routes that exist and work appear here. Add a link when its workflow ships.
const NAV = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/business", label: "Business profile" },
  { href: "/market", label: "Market" },
  { href: "/knowledge", label: "Knowledge" },
  { href: "/icps", label: "ICPs" },
  { href: "/discovery", label: "Discovery" },
  { href: "/prospects", label: "Prospects" },
  { href: "/people", label: "People" },
  { href: "/opportunities", label: "Opportunities" },
  { href: "/drafts", label: "Drafts" },
  { href: "/pipeline", label: "Pipeline" },
  { href: "/assistant", label: "Assistant" },
  { href: "/performance", label: "Performance" },
  { href: "/reports", label: "Reports" },
  { href: "/sources", label: "Sources" },
  { href: "/settings", label: "Settings" },
];

export default function AppLayout({ children }: { children: ReactNode }) {
  const { state, signOut, switchWorkspace, switchAccount } = useAuth();
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [verifyMsg, setVerifyMsg] = useState<string | null>(null);
  const accountId = state.status === "authenticated" ? state.me.account.id : null;

  useEffect(() => {
    if (!accountId) return;
    api<Workspace[]>("/workspaces").then(setWorkspaces).catch(() => setWorkspaces([]));
  }, [accountId]);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (state.status === "anonymous") router.replace("/login");
  }, [state.status, router]);

  if (state.status !== "authenticated") {
    return <main className="p-10"><Spinner label="Checking your session" /></main>;
  }
  const { me } = state;

  return (
    <div className="min-h-screen md:grid md:grid-cols-[15rem_1fr]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:rounded focus:bg-surface focus:px-3 focus:py-2">Skip to content</a>
      <aside className="border-b border-border bg-navy text-white md:min-h-screen md:border-b-0 md:border-r">
        <div className="flex items-center justify-between gap-4 px-5 py-4 md:block">
          <div>
            <p className="text-base font-semibold">ProspectOS</p>
            <p className="mt-0.5 text-xs text-white/60">{me.account.name} · {me.workspace.name}</p>
          </div>
          <nav aria-label="Main" className="flex gap-1 md:mt-6 md:flex-col">
            {NAV.map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`rounded-lg px-3 py-2 text-sm ${active ? "bg-white/12 font-medium text-white" : "text-white/70 hover:text-white"}`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>
      </aside>
      <div className="min-w-0">
        <header className="flex items-center justify-end gap-3 border-b border-border bg-surface px-6 py-3">
          {me.accounts.length > 1 && (
            <select aria-label="Account" value={me.account.id} onChange={(e) => switchAccount(e.target.value)} className="min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm">
              {me.accounts.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          )}
          {workspaces.length > 1 && (
            <select aria-label="Workspace" value={me.workspace.id} onChange={(e) => switchWorkspace(e.target.value)} className="min-h-10 rounded-lg border border-border-strong bg-surface px-2 text-sm">
              {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
            </select>
          )}
          <span className="text-sm text-fg-muted">{me.user.full_name} <span className="text-fg-subtle">({me.role})</span></span>
          <Button variant="secondary" onClick={() => signOut().then(() => router.replace("/login"))}>Sign out</Button>
        </header>
        {!me.email_verified && (
          <div className="mx-auto max-w-5xl px-6 pt-6">
            <Alert tone="warn">
              Your email address is not confirmed yet.{" "}
              <button className="font-medium underline underline-offset-4" onClick={() => api<{ sent: boolean }>("/auth/resend-verification", { method: "POST" })
                .then((r) => setVerifyMsg(r.sent ? "Sent. Check your inbox." : "Email is not set up on this server, so no message could be sent."))
                .catch(() => setVerifyMsg("Could not send right now."))}>Send the link again</button>
              {verifyMsg && <span className="ml-2">{verifyMsg}</span>}
            </Alert>
          </div>
        )}
        {me.account.beta_status !== "approved" && (
          <div className="mx-auto max-w-5xl px-6 pt-6">
            <Alert tone="warn">
              {me.account.beta_status === "suspended"
                ? "Research and AI actions are switched off for this account. Contact RayneOps if you think this is a mistake."
                : "Your account is waiting for beta approval. You can fill in your profile and add notes now; research and AI actions switch on once you are approved."}
            </Alert>
          </div>
        )}
        <main id="main" className="mx-auto max-w-5xl px-6 py-8">{children}</main>
      </div>
    </div>
  );
}

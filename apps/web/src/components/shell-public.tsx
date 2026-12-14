import Link from "next/link";
import type { ReactNode } from "react";

export function PublicShell({ title, intro, children }: { title: string; intro?: string; children: ReactNode }) {
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6 py-12">
      <p className="text-sm font-semibold text-accent">ProspectOS</p>
      <h1 className="mt-2 text-2xl font-semibold tracking-tight">{title}</h1>
      {intro && <p className="mt-2 text-sm text-fg-muted">{intro}</p>}
      <div className="mt-8">{children}</div>
      <p className="mt-6 text-sm text-fg-muted"><Link href="/login" className="font-medium text-accent underline underline-offset-4">Back to sign in</Link></p>
    </main>
  );
}

import Link from "next/link";
import type { ReactNode } from "react";

export function PublicShell({ title, intro, children }: { title: string; intro?: string; children: ReactNode }) {
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="hero-glow hidden flex-col justify-between p-12 text-white lg:flex">
        <Link href="/" className="font-[family-name:var(--font-grotesk)] text-lg font-semibold">ProspectOS</Link>
        <div>
          <p className="max-w-sm font-[family-name:var(--font-grotesk)] text-3xl font-semibold leading-snug">Know which companies are worth pursuing, and exactly why.</p>
          <p className="mt-4 max-w-sm text-sm text-white/70">Every claim shows its evidence. Nothing is sent without you.</p>
        </div>
        <p className="text-xs text-white/50">Private beta</p>
      </aside>
      <main className="mx-auto flex min-h-screen w-full max-w-md flex-col justify-center px-6 py-12">
        <Link href="/" className="font-[family-name:var(--font-grotesk)] text-sm font-semibold text-accent lg:hidden">ProspectOS</Link>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">{title}</h1>
        {intro && <p className="mt-2 text-sm text-fg-muted">{intro}</p>}
        <div className="mt-8">{children}</div>
        <p className="mt-6 text-sm text-fg-muted"><Link href="/login" className="font-medium text-accent underline underline-offset-4">Back to sign in</Link></p>
      </main>
    </div>
  );
}

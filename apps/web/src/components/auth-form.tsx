"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Alert, Button, Field } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const { state, signIn, register } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (state.status === "authenticated") router.replace("/dashboard");
  }, [state.status, router]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const form = new FormData(event.currentTarget);
    const get = (key: string) => String(form.get(key) ?? "").trim();
    setBusy(true);
    try {
      if (mode === "login") await signIn(get("email"), String(form.get("password") ?? ""));
      else await register({ email: get("email"), password: String(form.get("password") ?? ""), full_name: get("full_name"), company_name: get("company_name") });
      router.replace("/dashboard");
    } catch (e) {
      setError(
        e instanceof ApiError
          ? e.code === "email_exists" ? "An account with this email already exists. Sign in instead." : e.message
          : "Could not reach the server. Please try again.",
      );
      setBusy(false);
    }
  }

  const isLogin = mode === "login";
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
      <h1 className="mt-2 text-2xl font-semibold tracking-tight">{isLogin ? "Sign in" : "Create your account"}</h1>
      <p className="mt-2 text-sm text-fg-muted">{isLogin ? "Welcome back." : "Set up a workspace for your company."}</p>
      <form onSubmit={onSubmit} className="mt-8 space-y-4" noValidate={false}>
        {!isLogin && <Field id="full_name" name="full_name" label="Your name" autoComplete="name" required maxLength={200} />}
        {!isLogin && <Field id="company_name" name="company_name" label="Company" autoComplete="organization" required maxLength={200} />}
        <Field id="email" name="email" type="email" label="Work email" autoComplete="email" required />
        <Field
          id="password" name="password" type="password" label="Password" required minLength={isLogin ? 1 : 10}
          autoComplete={isLogin ? "current-password" : "new-password"} hint={isLogin ? undefined : "At least 10 characters."}
        />
        {isLogin && <p className="text-right text-sm"><Link href="/forgot-password" className="text-accent underline underline-offset-4">Forgot your password?</Link></p>}
        {error && <Alert>{error}</Alert>}
        <Button type="submit" disabled={busy} className="w-full">{busy ? "Please wait…" : isLogin ? "Sign in" : "Create account"}</Button>
      </form>
      <p className="mt-6 text-sm text-fg-muted">
        {isLogin ? "New to ProspectOS? " : "Already have an account? "}
        <Link href={isLogin ? "/register" : "/login"} className="font-medium text-accent underline underline-offset-4">
          {isLogin ? "Create an account" : "Sign in"}
        </Link>
      </p>
    </main>
    </div>
  );
}

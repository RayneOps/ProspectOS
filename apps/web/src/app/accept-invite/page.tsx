"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";

import { PublicShell } from "@/components/shell-public";
import { Alert, Button, Field } from "@/components/ui";
import { api, ApiError, setAccessToken } from "@/lib/api";
import { useAuth } from "@/lib/auth";

function Form() {
  const token = useSearchParams().get("token") ?? "";
  const { reload } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true); setError(null);
    try {
      const data = await api<{ access_token: string }>("/auth/accept-invite", {
        method: "POST", auth: false,
        json: { token, password: String(f.get("password") ?? ""), full_name: String(f.get("full_name") ?? "").trim() || null },
      });
      setAccessToken(data.access_token);
      await reload();
      router.replace("/dashboard");
    } catch (err) { setError(err instanceof ApiError ? err.message : "Could not reach the server."); setBusy(false); }
  }

  if (!token) return <Alert>This link is missing its token. Ask for a new invitation.</Alert>;
  return (
    <form onSubmit={submit} className="space-y-4">
      <Field id="full_name" name="full_name" label="Your name" autoComplete="name" hint="Only needed if you are new to ProspectOS." />
      <Field id="password" name="password" type="password" label="Password" autoComplete="current-password" minLength={10} required
        hint="New here? Choose a password (10+ characters). Already have an account? Enter your current password." />
      {error && <Alert>{error}</Alert>}
      <Button type="submit" disabled={busy} className="w-full">{busy ? "Please wait…" : "Join"}</Button>
    </form>
  );
}

export default function AcceptInvitePage() {
  return <PublicShell title="Accept your invitation"><Suspense><Form /></Suspense></PublicShell>;
}

"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";

import { PublicShell } from "@/components/shell-public";
import { Alert, Button, Field } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

function Form() {
  const token = useSearchParams().get("token") ?? "";
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    if (f.get("password") !== f.get("confirm")) return setError("The two passwords do not match.");
    setBusy(true); setError(null);
    try {
      await api("/auth/reset-password", { method: "POST", auth: false, json: { token, password: String(f.get("password") ?? "") } });
      router.replace("/login?reset=1");
    } catch (err) { setError(err instanceof ApiError ? err.message : "Could not reach the server."); setBusy(false); }
  }

  if (!token) return <Alert>This link is missing its token. Request a new one.</Alert>;
  return (
    <form onSubmit={submit} className="space-y-4">
      <Field id="password" name="password" type="password" label="New password" autoComplete="new-password" minLength={10} required hint="At least 10 characters." />
      <Field id="confirm" name="confirm" type="password" label="Repeat new password" autoComplete="new-password" minLength={10} required />
      {error && <Alert>{error}</Alert>}
      <Button type="submit" disabled={busy} className="w-full">{busy ? "Please wait…" : "Set new password"}</Button>
      <p className="text-xs text-fg-subtle">You will be signed out everywhere and asked to sign in again.</p>
    </form>
  );
}

export default function ResetPasswordPage() {
  return <PublicShell title="Choose a new password"><Suspense><Form /></Suspense></PublicShell>;
}

"use client";

import { useState, type FormEvent } from "react";

import { PublicShell } from "@/components/shell-public";
import { Alert, Button, Field } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      await api("/auth/forgot-password", { method: "POST", auth: false, json: { email: String(new FormData(e.currentTarget).get("email") ?? "") } });
      setDone(true);
    } catch (err) { setError(err instanceof ApiError ? err.message : "Could not reach the server."); } finally { setBusy(false); }
  }

  return (
    <PublicShell title="Reset your password" intro="Enter your email and we will send a link if an account exists.">
      {done ? <Alert tone="info">If an account exists for that email, a reset link is on its way. The link works for 30 minutes.</Alert> : (
        <form onSubmit={submit} className="space-y-4">
          <Field id="email" name="email" type="email" label="Email" autoComplete="email" required />
          {error && <Alert>{error}</Alert>}
          <Button type="submit" disabled={busy} className="w-full">{busy ? "Please wait…" : "Send reset link"}</Button>
        </form>
      )}
    </PublicShell>
  );
}

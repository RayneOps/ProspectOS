"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { PublicShell } from "@/components/shell-public";
import { Alert, Spinner } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

function Check() {
  const token = useSearchParams().get("token") ?? "";
  const [state, setState] = useState<"working" | "ok" | string>(token ? "working" : "This link is missing its token.");

  useEffect(() => {
    if (!token) return;
    api("/auth/verify-email", { method: "POST", auth: false, json: { token } })
      .then(() => setState("ok"))
      .catch((e) => setState(e instanceof ApiError ? e.message : "Could not reach the server."));
  }, [token]);

  if (state === "working") return <Spinner label="Confirming your email" />;
  return state === "ok" ? <Alert tone="info">Your email address is confirmed.</Alert> : <Alert>{state}</Alert>;
}

export default function VerifyEmailPage() {
  return <PublicShell title="Confirm your email"><Suspense><Check /></Suspense></PublicShell>;
}

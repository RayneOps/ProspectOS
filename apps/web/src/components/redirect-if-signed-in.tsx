"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useAuth } from "@/lib/auth";

/** On the public landing page, send people who are already signed in to their dashboard. */
export function RedirectIfSignedIn() {
  const { state } = useAuth();
  const router = useRouter();
  useEffect(() => { if (state.status === "authenticated") router.replace("/dashboard"); }, [state.status, router]);
  return null;
}

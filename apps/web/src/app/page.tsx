"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { Spinner } from "@/components/ui";
import { useAuth } from "@/lib/auth";

export default function Home() {
  const { state } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (state.status === "authenticated") router.replace("/dashboard");
    if (state.status === "anonymous") router.replace("/login");
  }, [state.status, router]);
  return <main className="p-10"><Spinner /></main>;
}

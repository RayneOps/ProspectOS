"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { api, ApiError, refreshAccessToken, setAccessToken, setAccountId, setWorkspaceId, type Me } from "@/lib/api";

// Non-secret ids only. Never tokens.
const KEY_WS = "prospectos.workspace";
const KEY_ACCT = "prospectos.account";
const read = (k: string) => (typeof window === "undefined" ? null : window.localStorage.getItem(k));
const write = (k: string, v: string | null) => (v ? window.localStorage.setItem(k, v) : window.localStorage.removeItem(k));

type AuthState =
  | { status: "loading" }
  | { status: "anonymous" }
  | { status: "authenticated"; me: Me };

type AuthContextValue = {
  state: AuthState;
  signIn: (email: string, password: string) => Promise<void>;
  register: (input: { email: string; password: string; full_name: string; company_name: string }) => Promise<void>;
  signOut: () => Promise<void>;
  reload: () => Promise<void>;
  switchWorkspace: (id: string) => Promise<void>;
  switchAccount: (id: string) => Promise<void>;
  can: (permission: string) => boolean;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: "loading" });

  const loadMe = useCallback(async () => {
    const attempt = async () => {
      const me = await api<Me>("/auth/me");
      setAccountId(me.account.id);
      setWorkspaceId(me.workspace.id);
      write(KEY_ACCT, me.account.id);
      write(KEY_WS, me.workspace.id);
      setState({ status: "authenticated", me });
    };
    try {
      // Restore the last account and workspace; fall back to the defaults if they are no longer allowed.
      setAccountId(read(KEY_ACCT));
      setWorkspaceId(read(KEY_WS));
      await attempt();
    } catch (error) {
      if (error instanceof ApiError && (error.code === "workspace_forbidden" || error.code === "account_forbidden")) {
        setAccountId(null);
        setWorkspaceId(null);
        write(KEY_ACCT, null);
        write(KEY_WS, null);
        await attempt();
        return;
      }
      if (error instanceof ApiError && error.status === 401) {
        setAccessToken(null);
        setState({ status: "anonymous" });
        return;
      }
      throw error;
    }
  }, []);

  const switchWorkspace = useCallback(async (id: string) => {
    write(KEY_WS, id);
    await loadMe();
  }, [loadMe]);

  const switchAccount = useCallback(async (id: string) => {
    write(KEY_ACCT, id);
    write(KEY_WS, null);
    await loadMe();
  }, [loadMe]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const ok = await refreshAccessToken();
      if (cancelled) return;
      if (!ok) return setState({ status: "anonymous" });
      try {
        await loadMe();
      } catch {
        if (!cancelled) setState({ status: "anonymous" });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [loadMe]);

  const signIn = useCallback(
    async (email: string, password: string) => {
      const data = await api<{ access_token: string }>("/auth/login", { method: "POST", json: { email, password }, auth: false });
      setAccessToken(data.access_token);
      await loadMe();
    },
    [loadMe],
  );

  const register = useCallback(
    async (input: { email: string; password: string; full_name: string; company_name: string }) => {
      const data = await api<{ access_token: string }>("/auth/register", { method: "POST", json: input, auth: false });
      setAccessToken(data.access_token);
      await loadMe();
    },
    [loadMe],
  );

  const signOut = useCallback(async () => {
    try {
      await api("/auth/logout", { method: "POST", auth: false });
    } finally {
      setAccessToken(null);
      setWorkspaceId(null);
      setAccountId(null);
      write(KEY_WS, null);
      write(KEY_ACCT, null);
      setState({ status: "anonymous" });
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      state,
      signIn,
      register,
      signOut,
      reload: loadMe,
      switchWorkspace,
      switchAccount,
      // Interface hint only. The API enforces every permission itself.
      can: (permission) => state.status === "authenticated" && state.me.permissions.includes(permission),
    }),
    [state, signIn, register, signOut, loadMe, switchWorkspace, switchAccount],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

import type { Session } from "@supabase/supabase-js";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError } from "./lib/api";
import { supabase } from "./lib/supabase";
import type { Me } from "./lib/types";

type AuthState =
  | { status: "loading" }
  | { status: "signed-out" }
  | { status: "no-access"; message: string }
  | { status: "signed-in"; me: Me };

const AuthContext = createContext<{ state: AuthState; signOut: () => Promise<void> } | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: "loading" });

  const load = useCallback(async (session: Session | null) => {
    if (!session) return setState({ status: "signed-out" });
    try {
      setState({ status: "signed-in", me: await api<Me>("/api/me") });
    } catch (e) {
      if (e instanceof ApiError && e.status === 403) setState({ status: "no-access", message: e.message });
      else if (e instanceof ApiError && e.status === 401) setState({ status: "signed-out" });
      else setState({ status: "no-access", message: "We couldn't reach Support Mate. Please try again shortly." });
    }
  }, []);

  useEffect(() => {
    const { data } = supabase.auth.onAuthStateChange((event, session) => {
      // Token refreshes don't change who is signed in.
      if (event === "TOKEN_REFRESHED") return;
      // Defer so Supabase finishes its own work before we call the API.
      setTimeout(() => void load(session), 0);
    });
    return () => data.subscription.unsubscribe();
  }, [load]);

  const signOut = useCallback(async () => {
    await supabase.auth.signOut();
  }, []);

  return <AuthContext.Provider value={{ state, signOut }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

/** The signed-in user. Only use inside pages rendered for signed-in users. */
export function useMe(): Me {
  const { state } = useAuth();
  if (state.status !== "signed-in") throw new Error("Not signed in");
  return state.me;
}

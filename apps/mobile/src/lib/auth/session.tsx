/**
 * The signed-in session: restores it at start-up from the stored refresh
 * token, exposes sign-in/up/out, and switches to "signed out (expired)" when
 * the API client reports that the session cannot be renewed.
 */
import type { AuthResponse, User } from "@archnova/shared-types";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { ApiClient } from "../api/client";
import { createApi, type Api } from "../api/endpoints";
import { config } from "../config";
import { tokenStore } from "./token-store";

export type SessionState =
  | { status: "loading" }
  | { status: "signedOut"; reason: "none" | "signedOut" | "expired" | "unavailable" }
  | { status: "signedIn"; user: User };

type SessionValue = {
  state: SessionState;
  api: Api;
  user: User | null;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (displayName: string, email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  setUser: (user: User) => void;
  retry: () => void;
};

const SessionContext = createContext<SessionValue | null>(null);

export function SessionProvider({ children, client: injected }: { children: ReactNode; client?: ApiClient }) {
  const [client] = useState(() => injected ?? new ApiClient({ baseUrl: config.apiUrl, store: tokenStore }));
  const api = useMemo(() => createApi(client), [client]);
  const [state, setState] = useState<SessionState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => client.onSessionEnded(() => setState({ status: "signedOut", reason: "expired" })), [client]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const restored = await client.restore();
        if (!restored) {
          if (!cancelled) setState({ status: "signedOut", reason: "none" });
          return;
        }
        const user = await api.me();
        if (!cancelled) setState({ status: "signedIn", user });
      } catch {
        // Network or server failure: keep the stored token for a retry.
        if (!cancelled) setState({ status: "signedOut", reason: "unavailable" });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [client, api, attempt]);

  const accept = useCallback(
    async (auth: AuthResponse) => {
      await client.setTokens(auth.tokens);
      setState({ status: "signedIn", user: auth.user });
    },
    [client],
  );

  const value = useMemo<SessionValue>(
    () => ({
      state,
      api,
      user: state.status === "signedIn" ? state.user : null,
      signIn: async (email, password) => accept(await api.login({ email, password })),
      signUp: async (displayName, email, password) => accept(await api.register({ displayName, email, password })),
      signOut: async () => {
        await client.logout();
        setState({ status: "signedOut", reason: "signedOut" });
      },
      setUser: (user) => setState({ status: "signedIn", user }),
      retry: () => {
        setState({ status: "loading" });
        setAttempt((n) => n + 1);
      },
    }),
    [state, api, client, accept],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession must be used inside <SessionProvider>");
  return value;
}

/** The API, for screens that are only reachable when signed in. */
export function useApi(): Api {
  return useSession().api;
}

/** The signed-in user; throws if used outside the protected app. */
export function useUser(): User {
  const { user } = useSession();
  if (!user) throw new Error("useUser requires a signed-in session");
  return user;
}

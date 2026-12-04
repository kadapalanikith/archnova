"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button, ButtonLink } from "@/components/ui/Button";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { capabilities } from "@/content/capabilities";
import { request } from "@/lib/client/api";
import { FormMessage } from "./Field";

type User = { id: string; email: string; displayName: string; preferredUnits: string; emailVerified: boolean; createdAt: string };

type State = { kind: "loading" } | { kind: "signed-out" } | { kind: "error"; message: string } | { kind: "ready"; user: User };

async function fetchSession(): Promise<State> {
  const result = await request<{ user: User | null }>("/api/auth/session");
  if (!result.ok) return { kind: "error", message: result.error.message };
  return result.data.user ? { kind: "ready", user: result.data.user } : { kind: "signed-out" };
}

export function AccountPanel({ welcome }: { welcome: boolean }) {
  const router = useRouter();
  const [state, setState] = useState<State>({ kind: "loading" });
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    let active = true;
    void fetchSession().then((next) => {
      if (active) setState(next);
    });
    return () => {
      active = false;
    };
  }, []);

  const retry = async () => {
    setState({ kind: "loading" });
    setState(await fetchSession());
  };

  async function signOut() {
    setSigningOut(true);
    await request("/api/auth/logout", { method: "POST" });
    setSigningOut(false);
    router.push("/login?signedout=1");
    router.refresh();
  }

  if (state.kind === "loading") {
    return (
      <p role="status" className="font-mono text-[13px] text-graphite">
        Loading your account…
      </p>
    );
  }
  if (state.kind === "error") {
    return (
      <div className="grid gap-5">
        <FormMessage kind="error">{state.message}</FormMessage>
        <Button variant="secondary" onClick={() => void retry()} className="justify-self-start">
          Try again
        </Button>
      </div>
    );
  }
  if (state.kind === "signed-out") {
    return (
      <div className="grid gap-6">
        <p className="text-[16px] text-ink-soft">You are not signed in.</p>
        <div className="flex flex-wrap gap-3">
          <ButtonLink href="/login">Sign in</ButtonLink>
          <ButtonLink href="/signup" variant="secondary">
            Create an account
          </ButtonLink>
        </div>
      </div>
    );
  }

  const { user } = state;
  const next = capabilities.filter((c) => c.status !== "available");
  return (
    <div className="grid gap-10">
      {welcome ? <FormMessage kind="success">Welcome to ArchNova, {user.displayName}. Your early-access account is ready.</FormMessage> : null}
      <dl className="grid gap-px border border-rule bg-rule sm:grid-cols-2">
        {[
          ["Name", user.displayName],
          ["Email", user.email],
          ["Units", user.preferredUnits === "imperial" ? "Imperial" : "Metric"],
          ["Member since", new Date(user.createdAt).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" })],
        ].map(([k, v]) => (
          <div key={k} className="bg-paper-raised p-4">
            <dt className="font-mono text-[11px] uppercase tracking-[0.14em] text-graphite">{k}</dt>
            <dd className="mt-1.5 break-words text-[16px] text-ink">{v}</dd>
          </div>
        ))}
      </dl>
      <div>
        <h2 className="font-display text-[1.75rem] text-ink">Coming to your account</h2>
        <p className="mt-2 text-[15px] text-ink-soft">The design workspace is not open yet. These are next — you will be able to use each as it is released.</p>
        <ul className="mt-5 border-t border-rule">
          {next.map((c) => (
            <li key={c.id} className="flex items-baseline justify-between gap-4 border-b border-rule py-3 text-[15px]">
              <span className="text-ink">{c.name}</span>
              <StatusBadge status={c.status} />
            </li>
          ))}
        </ul>
      </div>
      <div className="flex flex-wrap items-center gap-5">
        <Button variant="secondary" onClick={() => void signOut()} disabled={signingOut}>
          {signingOut ? "Signing out…" : "Sign out"}
        </Button>
        <Link href="/contact" className="text-[14px] text-ink-soft underline underline-offset-4 hover:text-ink">
          Request account deletion
        </Link>
      </div>
    </div>
  );
}

import type { Metadata } from "next";
import { AuthShell } from "@/components/forms/AuthShell";
import { LoginForm } from "@/components/forms/LoginForm";

export const metadata: Metadata = {
  title: "Sign in",
  description: "Sign in to your ArchNova account.",
  alternates: { canonical: "/login" },
};

export default async function LoginPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const params = await searchParams;
  const notice = params.reset ? "Your password has been changed. Sign in with your new password." : params.signedout ? "You have signed out." : undefined;
  return (
    <AuthShell eyebrow="Account" title="Sign in.">
      <LoginForm notice={notice} />
    </AuthShell>
  );
}

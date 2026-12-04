import type { Metadata } from "next";
import { AuthShell } from "@/components/forms/AuthShell";
import { SignupForm } from "@/components/forms/SignupForm";

export const metadata: Metadata = {
  title: "Create your account",
  description: "Join ArchNova early access. Free, no card needed.",
  alternates: { canonical: "/signup" },
};

export default function SignupPage() {
  return (
    <AuthShell eyebrow="Early access" title="Create your account." lead="Free while ArchNova is in development. No card needed.">
      <SignupForm />
    </AuthShell>
  );
}

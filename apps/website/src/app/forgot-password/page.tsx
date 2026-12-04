import type { Metadata } from "next";
import { AuthShell } from "@/components/forms/AuthShell";
import { ForgotPasswordForm } from "@/components/forms/ForgotPasswordForm";

export const metadata: Metadata = {
  title: "Reset your password",
  robots: { index: false },
};

export default function ForgotPasswordPage() {
  return (
    <AuthShell eyebrow="Account" title="Reset your password." lead="Enter the email address you signed up with and we will send you a link to choose a new password.">
      <ForgotPasswordForm />
    </AuthShell>
  );
}

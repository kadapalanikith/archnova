import type { Metadata } from "next";
import { AuthShell } from "@/components/forms/AuthShell";
import { ResetPasswordForm } from "@/components/forms/ResetPasswordForm";

export const metadata: Metadata = {
  title: "Choose a new password",
  robots: { index: false },
  // The token is in the URL: do not leak it to other sites.
  referrer: "no-referrer",
};

export default async function ResetPasswordPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { token } = await searchParams;
  return (
    <AuthShell eyebrow="Account" title="Choose a new password." lead="Resetting your password signs you out on every device.">
      <ResetPasswordForm token={typeof token === "string" && token ? token : null} />
    </AuthShell>
  );
}

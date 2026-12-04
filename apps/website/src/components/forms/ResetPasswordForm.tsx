"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { fieldErrors, formMessage, request } from "@/lib/client/api";
import { FormMessage, TextField } from "./Field";

export function ResetPasswordForm({ token }: { token: string | null }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);

  if (!token) {
    return (
      <div className="grid gap-6">
        <FormMessage kind="error">This page needs the link from your reset email. Request a new link if you no longer have it.</FormMessage>
        <Link href="/forgot-password" className="text-[15px] text-ink underline underline-offset-4">
          Request a reset link
        </Link>
      </div>
    );
  }

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const newPassword = String(data.get("newPassword") ?? "");
    const confirm = String(data.get("confirm") ?? "");
    const local: Record<string, string> = {};
    if (newPassword.length < 10) local.newPassword = "Use at least 10 characters.";
    if (confirm !== newPassword) local.confirm = "The passwords do not match.";
    setErrors(local);
    setMessage(null);
    if (Object.keys(local).length) return;

    setPending(true);
    const result = await request("/api/auth/password-reset/confirm", { body: { token, newPassword } });
    setPending(false);
    if (result.ok) {
      router.push("/login?reset=1");
      return;
    }
    setErrors(fieldErrors(result.error));
    setMessage(formMessage(result.error));
  }

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-6">
      {message ? (
        <FormMessage kind="error">
          {message}{" "}
          {message.includes("expired") ? (
            <Link href="/forgot-password" className="underline underline-offset-4">
              Request a new link
            </Link>
          ) : null}
        </FormMessage>
      ) : null}
      <TextField label="New password" name="newPassword" type="password" autoComplete="new-password" required minLength={10} maxLength={128} error={errors.newPassword} hint="At least 10 characters." />
      <TextField label="Confirm new password" name="confirm" type="password" autoComplete="new-password" required error={errors.confirm} />
      <Button type="submit" size="lg" disabled={pending} className="w-full sm:w-auto">
        {pending ? "Saving…" : "Set new password"}
      </Button>
    </form>
  );
}

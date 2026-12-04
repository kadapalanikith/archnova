"use client";

import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { fieldErrors, formMessage, request } from "@/lib/client/api";
import { FormMessage, TextField } from "./Field";

export function ForgotPasswordForm() {
  const [pending, setPending] = useState(false);
  const [sent, setSent] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const email = String(new FormData(event.currentTarget).get("email") ?? "").trim();
    setMessage(null);
    if (!email) {
      setErrors({ email: "Enter your email address." });
      return;
    }
    setErrors({});
    setPending(true);
    const result = await request("/api/auth/password-reset/request", { body: { email } });
    setPending(false);
    if (result.ok) {
      setSent(true);
      return;
    }
    setErrors(fieldErrors(result.error));
    setMessage(formMessage(result.error));
  }

  if (sent) {
    return (
      <div className="grid gap-6">
        <FormMessage kind="success">If an account uses that address, a reset link is on its way. It works once and expires after a short time.</FormMessage>
        <Link href="/login" className="text-[15px] text-ink underline underline-offset-4">
          Back to sign in
        </Link>
      </div>
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-6">
      {message ? <FormMessage kind="error">{message}</FormMessage> : null}
      <TextField label="Email address" name="email" type="email" autoComplete="email" required error={errors.email} />
      <Button type="submit" size="lg" disabled={pending} className="w-full sm:w-auto">
        {pending ? "Sending…" : "Send reset link"}
      </Button>
      <Link href="/login" className="text-[14px] text-ink-soft underline underline-offset-4 hover:text-ink">
        Back to sign in
      </Link>
    </form>
  );
}

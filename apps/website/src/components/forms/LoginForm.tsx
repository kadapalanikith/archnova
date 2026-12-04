"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { fieldErrors, formMessage, request } from "@/lib/client/api";
import { FormMessage, TextField } from "./Field";

export function LoginForm({ notice }: { notice?: string }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = { email: String(data.get("email") ?? "").trim(), password: String(data.get("password") ?? "") };
    const local: Record<string, string> = {};
    if (!body.email) local.email = "Enter your email address.";
    if (!body.password) local.password = "Enter your password.";
    setErrors(local);
    setMessage(null);
    if (Object.keys(local).length) return;

    setPending(true);
    const result = await request("/api/auth/login", { body });
    setPending(false);
    if (result.ok) {
      router.push("/account");
      router.refresh();
      return;
    }
    setErrors(fieldErrors(result.error));
    setMessage(formMessage(result.error));
  }

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-6">
      {notice && !message ? <FormMessage kind="success">{notice}</FormMessage> : null}
      {message ? <FormMessage kind="error">{message}</FormMessage> : null}
      <TextField label="Email address" name="email" type="email" autoComplete="email" required error={errors.email} />
      <div>
        <TextField label="Password" name="password" type="password" autoComplete="current-password" required error={errors.password} />
        <Link href="/forgot-password" className="mt-2 inline-block text-[14px] text-ink-soft underline underline-offset-4 hover:text-ink">
          Forgot your password?
        </Link>
      </div>
      <Button type="submit" size="lg" disabled={pending} className="w-full sm:w-auto">
        {pending ? "Signing in…" : "Sign in"}
      </Button>
      <p className="text-[14px] text-ink-soft">
        New to ArchNova?{" "}
        <Link href="/signup" className="text-ink underline underline-offset-4">
          Create an account
        </Link>
      </p>
    </form>
  );
}

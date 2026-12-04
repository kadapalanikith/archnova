"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { fieldErrors, formMessage, request } from "@/lib/client/api";
import { FormMessage, TextField } from "./Field";

export function SignupForm() {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);
  const [emailTaken, setEmailTaken] = useState(false);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = {
      displayName: String(data.get("displayName") ?? "").trim(),
      email: String(data.get("email") ?? "").trim(),
      password: String(data.get("password") ?? ""),
    };
    const local: Record<string, string> = {};
    if (!body.displayName) local.displayName = "Enter your name.";
    if (!body.email) local.email = "Enter your email address.";
    if (body.password.length < 10) local.password = "Use at least 10 characters.";
    if (data.get("terms") !== "on") local.terms = "Please accept the terms to continue.";
    setErrors(local);
    setMessage(null);
    setEmailTaken(false);
    if (Object.keys(local).length) return;

    setPending(true);
    const result = await request<{ user: unknown }>("/api/auth/register", { body });
    setPending(false);
    if (result.ok) {
      router.push("/account?welcome=1");
      router.refresh();
      return;
    }
    setErrors(fieldErrors(result.error));
    setEmailTaken(result.error.code === "email_taken");
    setMessage(formMessage(result.error));
  }

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-6" aria-describedby={message ? "signup-message" : undefined}>
      {message ? (
        <div id="signup-message">
          <FormMessage kind="error">
            {message}{" "}
            {emailTaken ? (
              <>
                <Link href="/login" className="underline underline-offset-4">
                  Sign in
                </Link>{" "}
                or{" "}
                <Link href="/forgot-password" className="underline underline-offset-4">
                  reset your password
                </Link>
                .
              </>
            ) : null}
          </FormMessage>
        </div>
      ) : null}
      <TextField label="Your name" name="displayName" autoComplete="name" required maxLength={80} error={errors.displayName} />
      <TextField label="Email address" name="email" type="email" autoComplete="email" required error={errors.email} />
      <TextField
        label="Password"
        name="password"
        type="password"
        autoComplete="new-password"
        required
        minLength={10}
        maxLength={128}
        error={errors.password}
        hint="At least 10 characters. A few unrelated words make a strong password."
      />
      <div>
        <label className="flex items-start gap-3 text-[14px] leading-relaxed text-ink-soft">
          <input type="checkbox" name="terms" className="mt-1 size-4 accent-ink" aria-invalid={errors.terms ? true : undefined} aria-describedby={errors.terms ? "terms-error" : undefined} />
          <span>
            I agree to the{" "}
            <Link href="/terms" className="text-ink underline underline-offset-4">
              terms
            </Link>{" "}
            and have read the{" "}
            <Link href="/privacy" className="text-ink underline underline-offset-4">
              privacy policy
            </Link>
            . I understand ArchNova designs must be reviewed by a qualified professional before building.
          </span>
        </label>
        {errors.terms ? (
          <p id="terms-error" className="mt-1.5 text-[13px] text-accent-deep">
            {errors.terms}
          </p>
        ) : null}
      </div>
      <Button type="submit" size="lg" disabled={pending} className="w-full sm:w-auto">
        {pending ? "Creating your account…" : "Create account"}
      </Button>
      <p className="text-[14px] text-ink-soft">
        Already have an account?{" "}
        <Link href="/login" className="text-ink underline underline-offset-4">
          Sign in
        </Link>
      </p>
    </form>
  );
}

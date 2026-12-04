"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { fieldErrors, formMessage, request } from "@/lib/client/api";
import { FormMessage, SelectField, TextArea, TextField } from "./Field";

const TOPICS = [
  { value: "general", label: "General question" },
  { value: "early_access", label: "Early access" },
  { value: "professional", label: "I design homes for clients" },
  { value: "privacy", label: "Privacy or my data" },
  { value: "support", label: "Problem with my account" },
];

export function ContactForm() {
  const [pending, setPending] = useState(false);
  const [sent, setSent] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = {
      name: String(data.get("name") ?? "").trim(),
      email: String(data.get("email") ?? "").trim(),
      topic: String(data.get("topic") ?? "general"),
      message: String(data.get("message") ?? "").trim(),
      website: String(data.get("website") ?? ""),
    };
    const local: Record<string, string> = {};
    if (!body.name) local.name = "Enter your name.";
    if (!body.email) local.email = "Enter your email address.";
    if (body.message.length < 10) local.message = "Write at least 10 characters.";
    setErrors(local);
    setMessage(null);
    if (Object.keys(local).length) return;

    setPending(true);
    const result = await request("/api/contact", { body });
    setPending(false);
    if (result.ok) {
      setSent(true);
      return;
    }
    setErrors(fieldErrors(result.error));
    setMessage(formMessage(result.error));
  }

  if (sent) {
    return <FormMessage kind="success">Thank you — your message has been received. We read every message and reply to those that need an answer.</FormMessage>;
  }

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-6">
      {message ? <FormMessage kind="error">{message}</FormMessage> : null}
      <div className="grid gap-6 sm:grid-cols-2">
        <TextField label="Name" name="name" autoComplete="name" required maxLength={80} error={errors.name} />
        <TextField label="Email address" name="email" type="email" autoComplete="email" required error={errors.email} />
      </div>
      <SelectField label="Topic" name="topic" options={TOPICS} defaultValue="general" error={errors.topic} />
      <TextArea label="Message" name="message" required minLength={10} maxLength={5000} error={errors.message} hint="Tell us about your plot or project, or what you would like ArchNova to do." />
      {/* Honeypot: hidden from people and assistive technology. */}
      <div aria-hidden className="absolute -left-[9999px] size-px overflow-hidden">
        <label>
          Leave this empty
          <input type="text" name="website" tabIndex={-1} autoComplete="off" />
        </label>
      </div>
      <p className="text-[13px] text-graphite">We use your details only to reply. See the privacy policy.</p>
      <Button type="submit" size="lg" disabled={pending} className="w-full sm:w-auto sm:justify-self-start">
        {pending ? "Sending…" : "Send message"}
      </Button>
    </form>
  );
}

"use client";

import { useId } from "react";
import { cn } from "@/lib/cn";

/** Accessible single-choice control (a radio group styled as segments). */
export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
  tone = "paper",
}: {
  label: string;
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  tone?: "paper" | "night";
}) {
  const name = useId();
  return (
    <fieldset className="min-w-0">
      <legend className={cn("mb-2 font-mono text-[11px] uppercase tracking-[0.14em]", tone === "night" ? "text-night-muted" : "text-graphite")}>{label}</legend>
      <div className={cn("inline-flex border", tone === "night" ? "border-night-line" : "border-rule-strong")}>
        {options.map((o) => {
          const checked = o.value === value;
          return (
            <label
              key={o.value}
              className={cn(
                "relative cursor-pointer px-3.5 py-2 text-[14px] transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent",
                tone === "night"
                  ? checked ? "bg-night-text text-night" : "text-night-text hover:bg-night-soft"
                  : checked ? "bg-ink text-paper" : "text-ink hover:bg-paper-deep",
              )}
            >
              <input type="radio" name={name} value={o.value} checked={checked} onChange={() => onChange(o.value)} className="sr-only" />
              {o.label}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

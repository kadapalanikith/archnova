import { useId } from "react";
import { cn } from "@/lib/cn";

type Common = { label: string; name: string; error?: string; hint?: React.ReactNode; className?: string };

const control =
  "mt-2 block w-full border bg-paper-raised px-3.5 py-3 text-[16px] text-ink placeholder:text-graphite/70 focus:outline-2 focus:outline-offset-0 focus:outline-accent aria-[invalid=true]:border-accent";

function Wrapper({ id, label, error, hint, className, children }: Common & { id: string; children: React.ReactNode }) {
  return (
    <div className={className}>
      <label htmlFor={id} className="block text-[14px] font-medium text-ink">
        {label}
      </label>
      {children}
      {hint && !error ? (
        <p id={`${id}-hint`} className="mt-1.5 text-[13px] text-graphite">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={`${id}-error`} className="mt-1.5 text-[13px] text-accent-deep">
          {error}
        </p>
      ) : null}
    </div>
  );
}

export function TextField({ label, name, error, hint, className, ...input }: Common & React.InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <Wrapper id={id} label={label} name={name} error={error} hint={hint} className={className}>
      <input
        id={id}
        name={name}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
        className={cn(control, "border-rule-strong")}
        {...input}
      />
    </Wrapper>
  );
}

export function TextArea({ label, name, error, hint, className, ...input }: Common & React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const id = useId();
  return (
    <Wrapper id={id} label={label} name={name} error={error} hint={hint} className={className}>
      <textarea
        id={id}
        name={name}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
        className={cn(control, "min-h-40 border-rule-strong")}
        {...input}
      />
    </Wrapper>
  );
}

export function SelectField({
  label,
  name,
  error,
  hint,
  className,
  options,
  ...input
}: Common & React.SelectHTMLAttributes<HTMLSelectElement> & { options: { value: string; label: string }[] }) {
  const id = useId();
  return (
    <Wrapper id={id} label={label} name={name} error={error} hint={hint} className={className}>
      <select id={id} name={name} aria-invalid={error ? true : undefined} aria-describedby={error ? `${id}-error` : undefined} className={cn(control, "border-rule-strong")} {...input}>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </Wrapper>
  );
}

/** Form-level message: an error (role=alert) or a confirmation (role=status). */
export function FormMessage({ kind, children }: { kind: "error" | "success"; children: React.ReactNode }) {
  return (
    <div
      role={kind === "error" ? "alert" : "status"}
      className={cn("border-l-2 px-4 py-3 text-[15px] leading-relaxed", kind === "error" ? "border-accent bg-accent-wash/60 text-ink" : "border-sage bg-sage-wash text-ink")}
    >
      {children}
    </div>
  );
}

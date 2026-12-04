import { cn } from "@/lib/cn";
import { Eyebrow } from "./Eyebrow";

/** Section opener: index + label, a display headline, and an optional lead paragraph. */
export function SectionHeading({
  index,
  eyebrow,
  title,
  lead,
  tone = "paper",
  align = "split",
  className,
  as: Tag = "h2",
}: {
  index?: string;
  eyebrow: string;
  title: React.ReactNode;
  lead?: React.ReactNode;
  tone?: "paper" | "night";
  align?: "split" | "stack";
  className?: string;
  as?: "h1" | "h2";
}) {
  return (
    <div
      className={cn(
        "grid gap-6",
        align === "split" ? "lg:grid-cols-12 lg:items-end lg:gap-12" : "max-w-3xl",
        className,
      )}
    >
      <div className={align === "split" ? "lg:col-span-7" : undefined}>
        <Eyebrow index={index} tone={tone === "night" ? "night" : "default"}>
          {eyebrow}
        </Eyebrow>
        <Tag
          className={cn(
            "mt-5 font-display text-[2.6rem] leading-[1.02] tracking-[-0.01em] sm:text-5xl lg:text-[3.6rem]",
            tone === "night" ? "text-night-text" : "text-ink",
          )}
        >
          {title}
        </Tag>
      </div>
      {lead ? (
        <div className={align === "split" ? "lg:col-span-5 lg:pb-2" : undefined}>
          <p className={cn("text-[17px] leading-relaxed", tone === "night" ? "text-night-muted" : "text-ink-soft")}>{lead}</p>
        </div>
      ) : null}
    </div>
  );
}

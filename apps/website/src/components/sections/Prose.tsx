import { cn } from "@/lib/cn";

/** Long-form text with sensible rhythm (legal pages, approach notes). */
export function Prose({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <div
      className={cn(
        "max-w-[68ch] text-[16px] leading-[1.75] text-ink-soft",
        "[&_h2]:mt-14 [&_h2]:font-display [&_h2]:text-[2rem] [&_h2]:leading-tight [&_h2]:text-ink [&_h2:first-child]:mt-0",
        "[&_h3]:mt-8 [&_h3]:font-medium [&_h3]:text-ink",
        "[&_p]:mt-4 [&_ul]:mt-4 [&_ul]:list-disc [&_ul]:space-y-2 [&_ul]:pl-5 [&_ol]:mt-4 [&_ol]:list-decimal [&_ol]:space-y-2 [&_ol]:pl-5",
        "[&_a]:text-ink [&_a]:underline [&_a]:decoration-rule-strong [&_a]:underline-offset-4 hover:[&_a]:decoration-ink",
        "[&_strong]:font-medium [&_strong]:text-ink",
        className,
      )}
    >
      {children}
    </div>
  );
}

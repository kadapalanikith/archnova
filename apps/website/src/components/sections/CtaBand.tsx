import type { Route } from "next";
import { ButtonLink } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";

export function CtaBand({
  title = "Start with your plot.",
  text = "Create a free early-access account. You will be among the first to use each part of ArchNova as it is released.",
  primary = { href: "/signup" as Route, label: "Create your account" },
  secondary = { href: "/how-it-works" as Route, label: "See how it works" },
}: {
  title?: string;
  text?: string;
  primary?: { href: Route; label: string };
  secondary?: { href: Route; label: string };
}) {
  return (
    <section className="border-t border-rule bg-paper-deep">
      <Container className="grid gap-8 py-20 lg:grid-cols-12 lg:items-end lg:py-24">
        <div className="lg:col-span-7">
          <h2 className="font-display text-[2.6rem] leading-[1.02] text-ink sm:text-5xl lg:text-[4rem]">{title}</h2>
          <p className="mt-5 max-w-xl text-[17px] leading-relaxed text-ink-soft">{text}</p>
        </div>
        <div className="flex flex-wrap gap-3 lg:col-span-5 lg:justify-end">
          <ButtonLink href={primary.href} size="lg" arrow>
            {primary.label}
          </ButtonLink>
          <ButtonLink href={secondary.href} size="lg" variant="secondary">
            {secondary.label}
          </ButtonLink>
        </div>
      </Container>
    </section>
  );
}

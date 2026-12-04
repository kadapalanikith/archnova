import type { Metadata } from "next";
import { ButtonLink } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";

export const metadata: Metadata = { title: "Page not found", robots: { index: false } };

export default function NotFound() {
  return (
    <Container className="py-24 sm:py-32">
      <Eyebrow>Error 404</Eyebrow>
      <h1 className="mt-6 max-w-3xl font-display text-[3rem] leading-[1] text-ink sm:text-[4.5rem]">This page is not on the plan.</h1>
      <p className="mt-6 max-w-xl text-lg text-ink-soft">The address may be mistyped, or the page may have moved.</p>
      <div className="mt-10 flex flex-wrap gap-3">
        <ButtonLink href="/" arrow>
          Go to the home page
        </ButtonLink>
        <ButtonLink href="/features" variant="secondary">
          See features
        </ButtonLink>
      </div>
    </Container>
  );
}

import type { Metadata } from "next";
import Link from "next/link";
import { ContactForm } from "@/components/forms/ContactForm";
import { PageHeader } from "@/components/layout/PageHeader";
import { Container } from "@/components/ui/Container";

export const metadata: Metadata = {
  title: "Contact",
  description: "Questions about ArchNova, early access, professional use or your data — send us a message.",
  alternates: { canonical: "/contact" },
};

export default function ContactPage() {
  return (
    <>
      <PageHeader eyebrow="Contact" title="Tell us about your plot." lead="Questions, feedback, professional use, or a request about your data. Messages go straight to the people building ArchNova." />
      <Container className="grid gap-14 py-16 lg:grid-cols-12 lg:py-24">
        <div className="relative lg:col-span-7">
          <ContactForm />
        </div>
        <aside className="lg:col-span-4 lg:col-start-9">
          <dl className="grid gap-8">
            <div className="border-t border-ink pt-4">
              <dt className="font-mono text-[12px] uppercase tracking-[0.14em] text-ink">Before you write</dt>
              <dd className="mt-3 text-[15px] leading-relaxed text-ink-soft">
                Many questions are answered in the <Link href="/faq" className="text-ink underline underline-offset-4">FAQ</Link>.
              </dd>
            </div>
            <div className="border-t border-ink pt-4">
              <dt className="font-mono text-[12px] uppercase tracking-[0.14em] text-ink">Your data</dt>
              <dd className="mt-3 text-[15px] leading-relaxed text-ink-soft">
                To request a copy or deletion of your data, choose “Privacy or my data” and send from the email address on your account.
              </dd>
            </div>
            <div className="border-t border-ink pt-4">
              <dt className="font-mono text-[12px] uppercase tracking-[0.14em] text-ink">Not for emergencies</dt>
              <dd className="mt-3 text-[15px] leading-relaxed text-ink-soft">
                For questions about the safety of an existing or ongoing building, contact a licensed structural engineer or your local authority.
              </dd>
            </div>
          </dl>
        </aside>
      </Container>
    </>
  );
}

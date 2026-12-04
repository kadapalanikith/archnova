import type { Metadata } from "next";
import Link from "next/link";
import { PageHeader } from "@/components/layout/PageHeader";
import { LegalDraftNotice } from "@/components/sections/LegalDraftNotice";
import { Prose } from "@/components/sections/Prose";
import { Container } from "@/components/ui/Container";

export const metadata: Metadata = {
  title: "Terms and conditions",
  description: "The terms for using ArchNova during early access, including the limits of what its designs are for.",
  alternates: { canonical: "/terms" },
};

export default function TermsPage() {
  return (
    <>
      <PageHeader eyebrow="Legal" title="Terms and conditions" lead="Last updated 4 December 2026." />
      <Container className="py-16 lg:py-20">
        <LegalDraftNotice />
        <Prose className="mt-12">
          <h2>Early access</h2>
          <p>ArchNova is in development. Features may change, be unavailable or be withdrawn. Early access is free; we will give notice before introducing any charges.</p>

          <h2>Not professional advice</h2>
          <p>
            <strong>Designs produced or edited with ArchNova are for exploration and discussion only.</strong> They are not architectural, structural, engineering or legal advice, and they are not approved for construction. Before building, have any design reviewed by a licensed architect and a structural engineer, and obtain the approvals your local authority requires.
          </p>
          <p>Validation in ArchNova checks only the rules it implements. A design that passes is not thereby safe, compliant or buildable.</p>

          <h2>Vastu guidance</h2>
          <p>Vastu guidance, when available, is optional and advisory, reflects traditional interpretations that differ between practitioners, and never takes precedence over safety, regulations or professional advice.</p>

          <h2>Your account</h2>
          <ul>
            <li>Give accurate details and keep your password secure.</li>
            <li>You are responsible for activity under your account. Tell us promptly if you suspect misuse.</li>
            <li>Do not attempt to access other people’s data, disrupt the service or use it for anything unlawful.</li>
          </ul>

          <h2>Your content</h2>
          <p>You own the designs and information you put into ArchNova. You allow us to store and process them only to provide the service to you.</p>

          <h2>Availability and liability</h2>
          <p>The service is provided as it is during early access, without guarantees of availability or fitness for a particular purpose, to the extent the law allows. Keep your own copies of anything important.</p>

          <h2>Ending your use</h2>
          <p>You may stop using ArchNova at any time and ask for your account to be deleted through the <Link href="/contact">contact page</Link>. We may suspend accounts that break these terms.</p>

          <h2>Changes</h2>
          <p>We will update these terms as the product develops, change the date above, and tell account holders about material changes.</p>
        </Prose>
      </Container>
    </>
  );
}

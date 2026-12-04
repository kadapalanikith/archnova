import type { Metadata } from "next";
import Link from "next/link";
import { PageHeader } from "@/components/layout/PageHeader";
import { LegalDraftNotice } from "@/components/sections/LegalDraftNotice";
import { Prose } from "@/components/sections/Prose";
import { Container } from "@/components/ui/Container";

export const metadata: Metadata = {
  title: "Privacy policy",
  description: "What ArchNova collects, why, how it is protected and the choices you have.",
  alternates: { canonical: "/privacy" },
};

export default function PrivacyPage() {
  return (
    <>
      <PageHeader eyebrow="Legal" title="Privacy policy" lead="Last updated 4 December 2026." />
      <Container className="py-16 lg:py-20">
        <LegalDraftNotice />
        <Prose className="mt-12">
          <h2>Summary</h2>
          <p>We collect what is needed to give you an account and keep your designs, and nothing more. We do not sell your data, show advertising or use third-party analytics on this website.</p>

          <h2>What we collect</h2>
          <ul>
            <li><strong>Account details:</strong> your email address, display name and preferred units.</li>
            <li><strong>Password:</strong> stored only as an Argon2id hash. We cannot see your password.</li>
            <li><strong>Sessions:</strong> a record of each signed-in session, so you can end them; refresh tokens are stored only as hashes.</li>
            <li><strong>Projects and designs:</strong> plot dimensions, setbacks, requirements and every saved version of your designs.</li>
            <li><strong>Messages you send us:</strong> the name, email address and message you submit through the contact form.</li>
            <li><strong>Technical logs:</strong> request logs used to keep the service running and secure. They do not include passwords or tokens.</li>
          </ul>

          <h2>Cookies</h2>
          <p>
            This website sets only the cookies needed to keep you signed in: an access cookie and a refresh cookie, both marked HTTP-only so scripts cannot read them, and secure when served over HTTPS. There are no advertising or tracking cookies, so there is no cookie banner.
          </p>

          <h2>How we use it</h2>
          <ul>
            <li>To provide your account and store and validate your designs.</li>
            <li>To send messages you request, such as password-reset links.</li>
            <li>To answer messages you send us.</li>
            <li>To protect the service against abuse.</li>
          </ul>
          <p>
            When AI features are released, the parts of your brief and design needed to answer a request will be sent to the AI provider that processes it. This policy will name those providers and be updated before those features launch.
          </p>

          <h2>Who can see your designs</h2>
          <p>Only you. Projects are tied to your account, and requests for a project that is not yours are answered as if it does not exist.</p>

          <h2>How long we keep it</h2>
          <p>Account and project data is kept while your account exists. Contact messages are kept for as long as needed to respond and follow up.</p>

          <h2>Your choices</h2>
          <ul>
            <li>You can update your name and preferred units, change your password and sign out of every device.</li>
            <li>You can ask for a copy of your data, or for your account and projects to be deleted, through the <Link href="/contact">contact page</Link>. Self-service deletion is planned.</li>
          </ul>

          <h2>Changes</h2>
          <p>We will update the date above when this policy changes, and tell account holders by email about material changes.</p>
        </Prose>
      </Container>
    </>
  );
}

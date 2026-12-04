import type { Metadata } from "next";
import { AccountPanel } from "@/components/forms/AccountPanel";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Eyebrow";

export const metadata: Metadata = {
  title: "Your account",
  robots: { index: false },
};

export default async function AccountPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const { welcome } = await searchParams;
  return (
    <Container className="py-14 sm:py-20">
      <div className="max-w-3xl">
        <Eyebrow>Account</Eyebrow>
        <h1 className="mt-5 font-display text-[2.8rem] leading-[1.02] text-ink sm:text-[3.4rem]">Your account.</h1>
        <div className="mt-10">
          <AccountPanel welcome={welcome === "1"} />
        </div>
      </div>
    </Container>
  );
}

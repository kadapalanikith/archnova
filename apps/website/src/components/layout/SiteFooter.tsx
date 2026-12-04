import Link from "next/link";
import { Container } from "@/components/ui/Container";
import { footerNav, site } from "@/content/site";
import { Logo } from "./Logo";

export function SiteFooter() {
  return (
    <footer className="bg-night text-night-text">
      <Container className="py-16 lg:py-20">
        <div className="grid gap-12 lg:grid-cols-12">
          <div className="lg:col-span-4">
            <Logo tone="night" />
            <p className="mt-5 max-w-xs text-[15px] leading-relaxed text-night-muted">{site.tagline} Structured floor plans, 2D and 3D, with optional Vastu guidance.</p>
            <p className="mt-6 inline-flex items-center gap-2 border border-night-line px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.14em] text-night-muted">
              <span aria-hidden className="size-1.5 rounded-full bg-accent" />
              Early access
            </p>
          </div>
          <nav aria-label="Footer" className="grid grid-cols-2 gap-10 sm:grid-cols-4 lg:col-span-8">
            {footerNav.map((group) => (
              <div key={group.title}>
                <h2 className="font-mono text-[11px] uppercase tracking-[0.16em] text-night-muted">{group.title}</h2>
                <ul className="mt-4 space-y-2.5">
                  {group.links.map((link) => (
                    <li key={link.href}>
                      <Link href={link.href} className="text-[15px] text-night-text/90 hover:text-night-text hover:underline hover:underline-offset-4">
                        {link.label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>
        </div>
        <div className="mt-16 flex flex-col gap-4 border-t border-night-line pt-6 text-[13px] text-night-muted md:flex-row md:items-start md:justify-between">
          <p>© {new Date().getFullYear()} ArchNova. All rights reserved.</p>
          <p className="max-w-xl md:text-right">
            ArchNova designs are not a substitute for a licensed architect or structural engineer. Have every design reviewed and approved under your local regulations before building.
          </p>
        </div>
      </Container>
    </footer>
  );
}

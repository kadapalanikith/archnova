"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { buttonClasses } from "@/components/ui/Button";
import { cn } from "@/lib/cn";
import { mainNav, productLinks } from "@/content/site";
import { Logo } from "./Logo";

function ProductMenu({ active }: { active: boolean }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const ref = useRef<HTMLDivElement>(null);
  const pathname = usePathname();

  const [lastPath, setLastPath] = useState(pathname);
  if (pathname !== lastPath) {
    setLastPath(pathname);
    setOpen(false);
  }
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    const onClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [open]);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((v) => !v)}
        className={cn("flex items-center gap-1.5 py-2 text-[15px] hover:text-ink", active ? "text-ink" : "text-ink-soft")}
      >
        Product
        <svg aria-hidden viewBox="0 0 12 12" className={cn("size-3 transition-transform", open && "rotate-180")}>
          <path d="m2.5 4.5 3.5 3.5 3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.4" />
        </svg>
      </button>
      <div
        id={id}
        hidden={!open}
        className="absolute left-1/2 top-full z-50 mt-3 w-[380px] -translate-x-1/2 border border-rule-strong bg-paper-raised p-2 shadow-[0_20px_40px_-24px_rgb(26_25_23/0.35)]"
      >
        <ul>
          {productLinks.map((link) => (
            <li key={link.href}>
              <Link href={link.href} className="block px-4 py-3 hover:bg-paper-deep" onClick={() => setOpen(false)}>
                <span className="block text-[15px] font-medium text-ink">{link.label}</span>
                <span className="mt-0.5 block text-[13px] text-graphite">{link.description}</span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function MobileMenu({ open, onClose }: { open: boolean; onClose: () => void }) {
  const panelRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement as HTMLElement | null;
    panelRef.current?.querySelector<HTMLElement>("a,button")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab" && panelRef.current) {
        const items = panelRef.current.querySelectorAll<HTMLElement>("a,button");
        const first = items[0];
        const last = items[items.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last?.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first?.focus();
        }
      }
    };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
      previous?.focus();
    };
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div
      ref={panelRef}
      id="mobile-menu"
      role="dialog"
      aria-modal="true"
      aria-label="Site menu"
      className="fixed inset-0 z-50 overflow-y-auto bg-paper px-5 pb-10 pt-4 sm:px-8 lg:hidden"
    >
      <div className="flex h-12 items-center justify-between">
        <Logo />
        <button type="button" onClick={onClose} className="-mr-2 p-2" aria-label="Close menu">
          <svg aria-hidden viewBox="0 0 24 24" className="size-6">
            <path d="m5 5 14 14M19 5 5 19" stroke="currentColor" strokeWidth="1.5" />
          </svg>
        </button>
      </div>
      <nav aria-label="Mobile" className="mt-8">
        <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-graphite">Product</p>
        <ul className="mt-3 border-t border-rule">
          {productLinks.map((l) => (
            <li key={l.href} className="border-b border-rule">
              <Link href={l.href} onClick={onClose} className="block py-4 font-display text-[1.75rem] leading-tight">
                {l.label}
              </Link>
            </li>
          ))}
          {mainNav.map((l) => (
            <li key={l.href} className="border-b border-rule">
              <Link href={l.href} onClick={onClose} className="block py-4 font-display text-[1.75rem] leading-tight">
                {l.label}
              </Link>
            </li>
          ))}
        </ul>
        <div className="mt-8 grid gap-3">
          <Link href="/signup" onClick={onClose} className={buttonClasses("primary", "lg")}>
            Create your account
          </Link>
          <Link href="/login" onClick={onClose} className={buttonClasses("secondary", "lg")}>
            Sign in
          </Link>
        </div>
      </nav>
    </div>
  );
}

export function SiteHeader() {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const productActive = productLinks.some((l) => pathname === l.href);

  const [lastPath, setLastPath] = useState(pathname);
  if (pathname !== lastPath) {
    setLastPath(pathname);
    setMenuOpen(false);
  }

  return (
    <header className="sticky top-0 z-40 border-b border-rule bg-paper/95 backdrop-blur-[2px] supports-[backdrop-filter]:bg-paper/90">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50 focus:bg-ink focus:px-4 focus:py-2 focus:text-paper"
      >
        Skip to content
      </a>
      <div className="mx-auto flex h-16 w-full max-w-[1320px] items-center justify-between gap-6 px-5 sm:px-8 lg:px-12">
        <Logo />
        <nav aria-label="Main" className="hidden items-center gap-8 lg:flex">
          <ProductMenu active={productActive} />
          {mainNav.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              aria-current={pathname === link.href ? "page" : undefined}
              className={cn(
                "py-2 text-[15px] hover:text-ink",
                pathname === link.href ? "text-ink underline decoration-accent decoration-2 underline-offset-[10px]" : "text-ink-soft",
              )}
            >
              {link.label}
            </Link>
          ))}
        </nav>
        <div className="hidden items-center gap-5 lg:flex">
          <Link href="/login" className="text-[15px] text-ink-soft hover:text-ink">
            Sign in
          </Link>
          <Link href="/signup" className={buttonClasses("primary", "md")}>
            Create account
          </Link>
        </div>
        <button
          type="button"
          className="-mr-2 p-2 lg:hidden"
          aria-label="Open menu"
          aria-expanded={menuOpen}
          aria-controls="mobile-menu"
          onClick={() => setMenuOpen(true)}
        >
          <svg aria-hidden viewBox="0 0 24 24" className="size-6">
            <path d="M3 7h18M3 12h18M3 17h12" stroke="currentColor" strokeWidth="1.5" />
          </svg>
        </button>
      </div>
      <MobileMenu open={menuOpen} onClose={() => setMenuOpen(false)} />
    </header>
  );
}

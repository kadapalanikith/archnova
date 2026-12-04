import type { Route } from "next";

export const site = {
  name: "ArchNova",
  tagline: "Architectural design from the plot up.",
  description:
    "ArchNova helps you design a home from your plot dimensions: structured floor plans you can edit in 2D, view in 3D and check against optional Vastu guidance. In early access.",
  url: process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3100",
} as const;

export type NavLink = { href: Route; label: string; description?: string };

export const productLinks: NavLink[] = [
  { href: "/features", label: "Features", description: "Everything ArchNova does, and its status" },
  { href: "/ai-floor-plan-generation", label: "AI floor-plan generation", description: "From plot and brief to alternative layouts" },
  { href: "/2d-3d-design", label: "2D and 3D design", description: "One model, drawn as a plan and as a building" },
  { href: "/vastu", label: "Vastu intelligence", description: "Optional guidance with traceable sources" },
];

export const mainNav: NavLink[] = [
  { href: "/how-it-works", label: "How it works" },
  { href: "/pricing", label: "Pricing" },
  { href: "/about", label: "About" },
  { href: "/contact", label: "Contact" },
];

export const footerNav: { title: string; links: NavLink[] }[] = [
  {
    title: "Product",
    links: [
      { href: "/features", label: "Features" },
      { href: "/how-it-works", label: "How it works" },
      { href: "/ai-floor-plan-generation", label: "AI floor-plan generation" },
      { href: "/2d-3d-design", label: "2D and 3D design" },
      { href: "/vastu", label: "Vastu intelligence" },
      { href: "/pricing", label: "Pricing" },
    ],
  },
  {
    title: "Company",
    links: [
      { href: "/about", label: "About" },
      { href: "/contact", label: "Contact" },
      { href: "/faq", label: "FAQ" },
    ],
  },
  {
    title: "Account",
    links: [
      { href: "/signup", label: "Create account" },
      { href: "/login", label: "Sign in" },
      { href: "/account", label: "Your account" },
    ],
  },
  {
    title: "Legal",
    links: [
      { href: "/privacy", label: "Privacy policy" },
      { href: "/terms", label: "Terms and conditions" },
    ],
  },
];

export type Plan = {
  name: string;
  price: string;
  priceNote: string;
  description: string;
  includes: string[];
  cta: { href: "/signup" | "/contact"; label: string };
  current: boolean;
};

/**
 * Pricing has not been decided. The site says so plainly rather than
 * showing invented price points.
 */
export const plans: Plan[] = [
  {
    name: "Early access",
    price: "Free",
    priceNote: "while ArchNova is in development",
    description: "For people planning their own home who want to use each part of ArchNova as it is released.",
    includes: [
      "An ArchNova account",
      "Each new capability as it is released to early access",
      "A direct line for feedback that shapes what is built",
    ],
    cta: { href: "/signup", label: "Create your account" },
    current: true,
  },
  {
    name: "Professional",
    price: "To be announced",
    priceNote: "planned",
    description: "For architects, designers and builders who prepare plans for clients.",
    includes: ["Multiple client projects", "Exports for review and approval workflows", "Priority support"],
    cta: { href: "/contact", label: "Tell us what you need" },
    current: false,
  },
];

/** Every public page, with the heading it must show. */
export const pages: { path: string; h1: RegExp }[] = [
  { path: "/", h1: /Design the house/ },
  { path: "/features", h1: /Everything ArchNova does/ },
  { path: "/how-it-works", h1: /boundary of your plot/ },
  { path: "/ai-floor-plan-generation", h1: /Layouts computed/ },
  { path: "/2d-3d-design", h1: /Draw it as a plan/ },
  { path: "/vastu", h1: /Respect for tradition/ },
  { path: "/pricing", h1: /Free while we build it/ },
  { path: "/about", h1: /Good homes start/ },
  { path: "/contact", h1: /Tell us about your plot/ },
  { path: "/faq", h1: /Questions, answered/ },
  { path: "/privacy", h1: /Privacy policy/ },
  { path: "/terms", h1: /Terms and conditions/ },
  { path: "/signup", h1: /Create your account/ },
  { path: "/login", h1: /Sign in/ },
  { path: "/forgot-password", h1: /Reset your password/ },
  { path: "/reset-password", h1: /Choose a new password/ },
  { path: "/account", h1: /Your account/ },
];

export const uniqueEmail = (label: string) => `e2e-${label}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
export const PASSWORD = "correct horse battery staple";

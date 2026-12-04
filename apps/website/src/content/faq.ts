export type Faq = { q: string; a: string };

export const faqGroups: { title: string; items: Faq[] }[] = [
  {
    title: "The product",
    items: [
      {
        q: "What is ArchNova?",
        a: "A web application for designing a home from your plot: you describe the plot and what you need, ArchNova produces structured floor plans that you can edit in 2D, view in 3D and, if you choose, check against Vastu guidance.",
      },
      {
        q: "What can I use today?",
        a: "ArchNova is in early access. Today you can create an account and sign in. The service that stores projects, validates plots and setbacks and keeps a version history is built and tested; the screens that use it, the plan generator, the 2D editor, the 3D view, Vastu guidance and the assistant are in development or planned. Every feature on this site is labelled with its status.",
      },
      {
        q: "Are the floor plans on this website made by ArchNova?",
        a: "No. They are an illustrative sample drawn by hand for this website, and every place it appears says so. The drawings and 3D views of it are rendered live by the website's own code from the same design format the app uses.",
      },
      {
        q: "Will the AI invent room sizes?",
        a: "No. AI is used to understand your requirements and suggest changes. Dimensions and positions come from a solver working within your plot and setbacks, and every result is validated before it is shown. Where the AI is unsure, it asks.",
      },
    ],
  },
  {
    title: "Safety and approvals",
    items: [
      {
        q: "Can I build directly from an ArchNova plan?",
        a: "No. ArchNova helps you explore and communicate a design. Before building, have the design reviewed by a licensed architect and a structural engineer, and approved under your local building regulations.",
      },
      {
        q: "Does ArchNova check building regulations?",
        a: "It checks the rules you give it, such as setbacks, and basic geometric sanity such as overlapping rooms and doors that do not fit. It does not yet check any specific authority's regulations, and it will not claim to until those rules have been implemented and reviewed.",
      },
    ],
  },
  {
    title: "Vastu",
    items: [
      {
        q: "Is Vastu guidance mandatory?",
        a: "No. It is off unless you turn it on, and it is advisory only. It never overrides structural safety, building regulations, ventilation, daylight or accessibility.",
      },
      {
        q: "Where do the Vastu rules come from?",
        a: "Vastu is a traditional system with differing interpretations. ArchNova's rule set is being compiled with a cited source for each rule and will be reviewed before release. Until then, ArchNova shows direction zones only and no recommendations.",
      },
    ],
  },
  {
    title: "Account and data",
    items: [
      {
        q: "How much does it cost?",
        a: "Early access is free. Paid plans have not been decided; when they are, they will be announced before anything is charged.",
      },
      {
        q: "How is my data protected?",
        a: "Passwords are stored as Argon2id hashes, never in plain text. Sign-in tokens are held in secure, HTTP-only cookies. Each project is visible only to its owner. See the privacy policy for what is stored and why.",
      },
      {
        q: "Can I delete my account?",
        a: "Self-service deletion is not built yet. Until it is, request deletion through the contact page.",
      },
    ],
  },
];

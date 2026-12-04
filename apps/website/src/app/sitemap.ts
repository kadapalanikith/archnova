import type { MetadataRoute } from "next";
import { site } from "@/content/site";

export const publicPaths = [
  "/",
  "/features",
  "/how-it-works",
  "/ai-floor-plan-generation",
  "/2d-3d-design",
  "/vastu",
  "/pricing",
  "/about",
  "/contact",
  "/faq",
  "/privacy",
  "/terms",
  "/signup",
  "/login",
] as const;

export default function sitemap(): MetadataRoute.Sitemap {
  return publicPaths.map((path) => ({
    url: new URL(path, site.url).toString(),
    changeFrequency: path === "/" ? "weekly" : "monthly",
    priority: path === "/" ? 1 : path === "/privacy" || path === "/terms" ? 0.3 : 0.7,
  }));
}

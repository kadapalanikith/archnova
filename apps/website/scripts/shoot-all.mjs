// Full-page screenshots of each path, after animations settle.
// Usage: node scripts/shoot-all.mjs <baseUrl> <outDir> <width> <height> [paths...]
// Give paths without a leading slash ("home" for the home page), because Git
// Bash on Windows rewrites arguments that start with "/".
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";

const [base, out, w, h, ...paths] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: Number(w), height: Number(h) } });
for (const raw of paths) {
  const path = raw === "home" ? "" : raw.replace(/^\/+/, "");
  await page.goto(`${base}/${path}`, { waitUntil: "networkidle" });
  await page.waitForTimeout(2600);
  const name = `${raw === "home" ? "home" : path.replace(/\//g, "_")}-${w}.png`;
  await page.screenshot({ path: `${out}/${name}`, fullPage: true });
  console.log(name);
}
await browser.close();

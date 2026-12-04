/** Accessibility (axe, WCAG 2.1 AA) and responsive layout of every app screen. */
import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { createProjectViaApi, registerViaApi, signIn } from "./helpers";

const PROJECT_PAGES = ["", "/plot", "/requirements", "/workspace", "/history", "/settings"];

async function axe(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

test("signed-out screens have no WCAG 2.1 AA violations", async ({ page }) => {
  for (const path of ["/sign-in", "/sign-up", "/forgot-password"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(await axe(page), path).toEqual([]);
  }
});

test("signed-in screens have no WCAG 2.1 AA violations", async ({ page, request }) => {
  const user = await registerViaApi(request, "axe");
  const project = await createProjectViaApi(request, user, { name: "Accessible home", description: "For the audit" });
  await signIn(page, user.email);
  expect(await axe(page), "dashboard").toEqual([]);
  for (const path of ["/account", "/projects/new", ...PROJECT_PAGES.map((p) => `/projects/${project.id}${p}`)]) {
    await page.goto(path);
    await expect(page.getByRole("heading").first()).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect(await axe(page), path).toEqual([]);
  }
});

/** Elements wider than the viewport, ignoring intentional horizontal scrollers. */
async function overflowing(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const width = document.documentElement.clientWidth;
    const scrollsX = (el: Element | null): boolean => {
      for (let e = el; e; e = e.parentElement) {
        const o = getComputedStyle(e).overflowX;
        if ((o === "auto" || o === "scroll") && e.scrollWidth > e.clientWidth) return true;
      }
      return false;
    };
    const bad: string[] = [];
    for (const el of Array.from(document.body.querySelectorAll("*"))) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      if (r.right > width + 1 && !scrollsX(el.parentElement)) bad.push(`${el.tagName} ${(el.textContent ?? "").slice(0, 40)}`);
    }
    return bad.slice(0, 5);
  });
}

for (const width of [375, 768, 1280]) {
  test(`no horizontal overflow at ${width}px`, async ({ page, request }) => {
    await page.setViewportSize({ width, height: 900 });
    const user = await registerViaApi(request, `resp${width}`);
    const project = await createProjectViaApi(request, user, { name: "A rather long project name for a narrow phone screen" });
    await signIn(page, user.email);
    expect(await overflowing(page), "dashboard").toEqual([]);
    for (const path of ["/account", ...PROJECT_PAGES.map((p) => `/projects/${project.id}${p}`)]) {
      await page.goto(path);
      await expect(page.getByRole("heading").first()).toBeVisible();
      await page.waitForLoadState("networkidle");
      expect(await overflowing(page), path).toEqual([]);
    }
  });
}

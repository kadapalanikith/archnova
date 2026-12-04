import { expect, test } from "@playwright/test";
import { pages } from "./site";

/** Every internal link and CTA on every page leads somewhere that exists. */
test("all internal links resolve", async ({ page, request }) => {
  test.setTimeout(180_000);
  const targets = new Map<string, string>();
  for (const { path } of pages) {
    await page.goto(path);
    const hrefs = await page.locator("a[href]").evaluateAll((as) => as.map((a) => a.getAttribute("href") ?? ""));
    for (const href of hrefs) {
      if (href.startsWith("/") && !href.startsWith("//")) targets.set(href.split("#")[0]!, path);
      else if (href.startsWith("#")) {
        expect(await page.locator(href).count(), `${href} on ${path}`).toBeGreaterThan(0);
      } else {
        throw new Error(`Unexpected external or relative link ${href} on ${path}`);
      }
    }
  }
  expect(targets.size).toBeGreaterThan(15);
  for (const [href, from] of targets) {
    const response = await request.get(href);
    expect(response.status(), `${href} (linked from ${from})`).toBeLessThan(400);
  }
});

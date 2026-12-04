/**
 * Captures the screenshots in docs/screenshots (app-*.jpg). Skipped unless
 * SCREENSHOTS=1: `SCREENSHOTS=1 pnpm exec playwright test screenshots`.
 * The data is an illustrative example project created for the capture.
 */
import { expect, test, type Page } from "@playwright/test";
import path from "node:path";

import { apiURL } from "../playwright.config";
import { registerViaApi, signIn } from "./helpers";

const OUT = path.resolve(__dirname, "../../../docs/screenshots");

test.skip(!process.env.SCREENSHOTS, "set SCREENSHOTS=1 to capture screenshots");

async function shoot(page: Page, name: string) {
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, `${name}.jpg`), type: "jpeg", quality: 82, fullPage: true });
}

test("capture app screens", async ({ page, request }) => {
  test.setTimeout(180_000);
  const user = await registerViaApi(request, "shots", "Asha Rao");
  const headers = { Authorization: `Bearer ${user.accessToken}` };
  const post = async (url: string, data: unknown) => (await request.post(`${apiURL}${url}`, { data, headers })).json();
  const put = async (url: string, data: unknown) => expect((await request.put(`${apiURL}${url}`, { data, headers })).ok()).toBe(true);

  const main = await post("/projects", { name: "Lake house", description: "Corner plot, east-facing, near the lake." });
  await post("/projects", { name: "Weekend cottage", description: "Small plot in the hills." });
  await post("/projects", { name: "Courtyard house" });
  const flat = await post("/projects", { name: "City apartment refit" });
  await request.patch(`${apiURL}/projects/${flat.id}`, { data: { status: "archived" }, headers });
  await request.patch(`${apiURL}/projects/${main.id}`, { data: { status: "active" }, headers });

  const site = {
    site: {
      boundary: [{ x: 0, y: 0 }, { x: 9000, y: 0 }, { x: 9000, y: 15000 }, { x: 0, y: 15000 }],
      northAngleDeg: 90,
      roads: [{ edgeIndex: 0, widthMm: 9000 }, { edgeIndex: 1, widthMm: 6000 }],
      setbacks: { defaultMm: 0, perEdge: [{ edgeIndex: 0, distanceMm: 3000 }, { edgeIndex: 1, distanceMm: 1500 }, { edgeIndex: 2, distanceMm: 1500 }, { edgeIndex: 3, distanceMm: 1000 }] },
    },
    constraints: { source: "user", maxFloors: 3 },
  };
  await put(`/projects/${main.id}/site`, site);
  const floors = [{ level: 0, name: "Ground floor", heightMm: 3200 }, { level: 1, name: "First floor", heightMm: 3000 }];
  await put(`/projects/${main.id}/floors`, { floors });
  await put(`/projects/${main.id}/requirements`, {
    requirements: {
      bedrooms: 3, bathrooms: 3, attachedBathrooms: 2, kitchen: { count: 1, style: "semi_open" }, livingRooms: 1, dining: "with_kitchen",
      parking: { cars: 1, twoWheelers: 2, covered: true }, balconies: 2, staircase: "internal",
      additionalRooms: [{ type: "pooja", count: 1 }, { type: "study", count: 1 }],
      customRooms: [{ name: "Home office", count: 1, approxAreaSqm: 10 }],
      notes: "One bedroom on the ground floor for my parents.",
    },
  });
  const doc = (n: number) => ({
    schemaVersion: "1.0.0",
    metadata: { name: "Lake house", displayUnits: "metric", provenance: "manual" },
    site: site.site,
    constraints: site.constraints,
    building: { floors: floors.slice(0, n).map((f) => ({ id: `floor-${f.level}`, ...f })) },
  });
  const v1 = await post(`/projects/${main.id}/versions`, { baseVersionId: null, document: doc(1), message: "Plot from the survey", source: "manual" });
  await post(`/projects/${main.id}/versions`, { baseVersionId: v1.id, document: doc(2), message: "Added the first floor", source: "manual" });

  // The app scrolls inside the page, so a full-page capture needs a tall viewport.
  for (const [width, height, suffix] of [[1440, 1700, "1440"], [390, 2400, "390"]] as const) {
    await page.setViewportSize({ width, height });
    await page.goto("/sign-in");
    await shoot(page, `app-sign-in-${suffix}`);
    await signIn(page, user.email);
    await shoot(page, `app-dashboard-${suffix}`);
    for (const [section, name] of [["/plot", "plot"], ["/requirements", "requirements"], ["/workspace", "workspace"], ["/history", "history"]] as const) {
      await page.goto(`/projects/${main.id}${section}`);
      await expect(page.getByRole("heading").first()).toBeVisible();
      await shoot(page, `app-${name}-${suffix}`);
    }
    if (width > 1000) {
      await page.goto(`/projects/${main.id}`);
      await shoot(page, `app-project-${suffix}`);
      await page.goto("/sign-up");
      await page.evaluate(() => sessionStorage.clear());
    }
    await page.evaluate(() => sessionStorage.clear());
  }
});

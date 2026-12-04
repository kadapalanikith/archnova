import { expect, test } from "@playwright/test";

test.describe("navigation", () => {
  test("product menu opens, links work, Escape closes", async ({ page }) => {
    await page.goto("/");
    const trigger = page.getByRole("button", { name: "Product" });
    await trigger.click();
    await expect(trigger).toHaveAttribute("aria-expanded", "true");
    await page.keyboard.press("Escape");
    await expect(trigger).toHaveAttribute("aria-expanded", "false");
    await trigger.click();
    await page.getByRole("link", { name: /Vastu intelligence/ }).first().click();
    await expect(page).toHaveURL("/vastu");
    await expect(page.getByRole("button", { name: "Product" })).toHaveAttribute("aria-expanded", "false");
  });

  test("mobile menu traps focus, closes on Escape and navigates", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    const open = page.getByRole("button", { name: "Open menu" });
    await open.click();
    const dialog = page.getByRole("dialog", { name: "Site menu" });
    await expect(dialog).toBeVisible();
    await page.keyboard.press("Shift+Tab");
    expect(await dialog.evaluate((d) => d.contains(document.activeElement))).toBe(true);
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
    await expect(open).toBeFocused();
    await open.click();
    await dialog.getByRole("link", { name: "Pricing" }).click();
    await expect(page).toHaveURL("/pricing");
    await expect(dialog).toBeHidden();
  });

  test("current page is marked in the main navigation", async ({ page }) => {
    await page.goto("/about");
    await expect(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "About" })).toHaveAttribute("aria-current", "page");
  });
});

test.describe("demonstrations", () => {
  test("generation sequence steps through and validates", async ({ page }) => {
    await page.goto("/ai-floor-plan-generation");
    const steps = page.getByRole("list", { name: "Generation steps" });
    await steps.getByRole("button", { name: /Setbacks/ }).click();
    await expect(page.getByText("Buildable", { exact: true })).toBeVisible();
    await steps.getByRole("button", { name: /Validate/ }).click();
    const results = page.getByRole("list", { name: "Validation results" });
    await expect(results.getByRole("listitem")).toHaveCount(5);
    await expect(results).not.toContainText("failed");
    await expect(page.getByRole("img", { name: /Generation step 5/ })).toBeVisible();
  });

  test("2D/3D showcase switches views and floors", async ({ page }) => {
    await page.goto("/2d-3d-design");
    const view = page.getByRole("img", { name: /view of the sample residence/ }).first();
    await expect(view).toHaveAccessibleName(/Three-dimensional view .* ground floor$/);
    await page.getByText("Exploded", { exact: true }).click();
    await expect(view).toHaveAccessibleName(/exploded floors/);
    await page.getByText("2D plan", { exact: true }).click();
    await expect(view).toHaveAccessibleName(/^Plan view/);
    await expect(page.getByRole("slider")).toBeDisabled();
  });

  test("assistant previews, accepts, undoes and refuses", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /Swap the kitchen and the dining room/ }).click();
    await expect(page.getByText("Preview — not yet applied")).toBeVisible();
    await page.getByRole("button", { name: "Accept change" }).click();
    await expect(page.getByText("Applied as version 2")).toBeVisible();
    await page.getByRole("button", { name: "Undo last change" }).click();
    await expect(page.getByText("Sample residence — version 1")).toBeVisible();

    await page.getByRole("button", { name: /Extend the living room/ }).click();
    await expect(page.getByText(/Not applied: the change would build inside the front setback/)).toBeVisible();
    await expect(page.getByRole("button", { name: "Accept change" })).toHaveCount(0);
  });

  test("Vastu zones follow the plot orientation", async ({ page }) => {
    await page.goto("/vastu");
    const livingZone = page.getByRole("row", { name: /^Living/ }).getByRole("cell").nth(1);
    await expect(livingZone).toHaveText("South-west");
    await expect(page.getByText(/Main entrance faces/)).toContainText("South");
    await page.getByRole("button", { name: "Road faces north" }).click();
    await expect(livingZone).toHaveText("North-east");
    await expect(page.getByText(/Main entrance faces/)).toContainText("North");
    // Each preset's label must agree with the computed facing.
    for (const side of ["East", "West", "South"]) {
      await page.getByRole("button", { name: `Road faces ${side.toLowerCase()}` }).click();
      await expect(page.getByText(/Main entrance faces/)).toContainText(new RegExp(`faces ${side}\\.`));
    }
  });

  test("FAQ answers expand", async ({ page }) => {
    await page.goto("/faq");
    const question = page.getByText("Can I build directly from an ArchNova plan?");
    await question.click();
    await expect(page.getByText(/licensed architect and a structural engineer/).first()).toBeVisible();
  });
});

test("reduced motion shows the finished 3D view immediately", async ({ browser }) => {
  const context = await browser.newContext({ reducedMotion: "reduce" });
  const page = await context.newPage();
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Pause" })).toHaveCount(0);
  await context.close();
});

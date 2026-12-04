import { expect, test } from "@playwright/test";

import { createProjectViaApi, registerViaApi, signIn } from "./helpers";

test("search, filter and sort projects", async ({ page, request }) => {
  const user = await registerViaApi(request, "dash", "Meera Iyer");
  await createProjectViaApi(request, user, { name: "Banyan villa", description: "Weekend home" });
  await createProjectViaApi(request, user, { name: "apartment refit", status: "archived" });
  await createProjectViaApi(request, user, { name: "Courtyard house", description: "Near the lake", status: "active" });
  await createProjectViaApi(request, user, { name: "Dune house" });
  await signIn(page, user.email);

  const all = page.getByRole("heading", { name: "All projects" });
  await expect(all).toBeVisible();
  await expect(page.getByRole("heading", { name: "Recent projects" })).toBeVisible();
  await expect(page.getByText("4 projects")).toBeVisible();

  // Search covers names and descriptions, case-insensitively.
  await page.getByLabel("Search projects", { exact: true }).fill("LAKE");
  await expect(page.getByText("1 project match")).toBeVisible();
  await page.getByLabel("Search projects", { exact: true }).fill("");
  await expect(page.getByText("4 projects")).toBeVisible();

  await page.getByRole("radio", { name: "Archived" }).click();
  await expect(page.getByText("1 project match")).toBeVisible();

  await page.getByLabel("Search projects", { exact: true }).fill("villa");
  await expect(page.getByRole("heading", { name: "Nothing matches" })).toBeVisible();
  await page.getByRole("button", { name: "Clear search and filters" }).click();
  await expect(page.getByText("4 projects")).toBeVisible();

  // Sort by name (case-insensitive): apartment, Banyan, Courtyard.
  await page.getByRole("radio", { name: "Name" }).click();
  // The last three cards are the full list (the first three are "Recent").
  const cards = page.getByTestId("project-card");
  await expect(cards).toHaveCount(7);
  await expect(cards.nth(3)).toContainText("apartment refit");
  await expect(cards.nth(4)).toContainText("Banyan villa");
  await expect(cards.nth(5)).toContainText("Courtyard house");
});

test("validation errors are shown next to the fields", async ({ page, request }) => {
  const user = await registerViaApi(request, "valid");
  const project = await createProjectViaApi(request, user, { name: "Checks" });
  await signIn(page, user.email);

  await page.goto(`/projects/${project.id}/plot`);
  await page.getByLabel("Width (frontage)", { exact: true }).fill("abc");
  await page.getByLabel("Depth", { exact: true }).fill("10");
  await page.getByRole("button", { name: "Save plot and floors" }).click();
  await expect(page.getByText("Enter a number, for example 9.5.")).toBeVisible();
  await page.getByLabel("Width (frontage)", { exact: true }).fill("8");
  await page.getByLabel("Front", { exact: true }).fill("6");
  await page.getByLabel("Rear", { exact: true }).fill("5");
  await page.getByRole("button", { name: "Save plot and floors" }).click();
  await expect(page.getByText("Front and rear setbacks use the whole depth.")).toBeVisible();

  await page.goto(`/projects/${project.id}/requirements`);
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "More: Attached to a bedroom" }).click();
  await page.getByRole("button", { name: "Save requirements" }).click();
  await expect(page.getByText("Cannot be more than the number of bathrooms.")).toBeVisible();
});

test("custom plot shapes are drawn and saved", async ({ page, request }) => {
  const user = await registerViaApi(request, "custom");
  const project = await createProjectViaApi(request, user, { name: "L-shaped plot" });
  await signIn(page, user.email);
  await page.goto(`/projects/${project.id}/plot`);
  await page.getByRole("radio", { name: /^Custom/ }).click();
  const corners = [["0", "0"], ["12", "0"], ["12", "6"], ["6", "6"]];
  for (const [i, [x, y]] of corners.entries()) {
    const letter = String.fromCharCode(65 + i);
    await page.getByLabel(`Corner ${letter} x`).fill(x!);
    await page.getByLabel(`Corner ${letter} y`).fill(y!);
  }
  await page.getByRole("button", { name: "Add a corner" }).click();
  await page.getByLabel("Corner E x", { exact: true }).fill("6");
  await page.getByLabel("Corner E y", { exact: true }).fill("12");
  await page.getByRole("button", { name: "Add a corner" }).click();
  await page.getByLabel("Corner F x", { exact: true }).fill("0");
  await page.getByLabel("Corner F y", { exact: true }).fill("12");
  // The first side is a road by default.
  await expect(page.getByRole("checkbox", { name: "Side A–B is on a road" })).toBeChecked();
  await page.getByLabel("Road width", { exact: true }).fill("12");
  await expect(page.getByRole("img", { name: /Plot preview, 108 m²/ })).toBeVisible();
  await page.getByRole("button", { name: "Save plot and floors" }).click();
  await expect(page.getByText("Plot and floors saved.")).toBeVisible();
  await page.reload();
  await expect(page.getByRole("radio", { name: /^Custom/ })).toBeChecked();
  await expect(page.getByLabel("Corner F y", { exact: true })).toHaveValue("12");
});

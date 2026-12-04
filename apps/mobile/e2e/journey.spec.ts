/**
 * The Phase 3 completion criteria, end to end through the UI: register, sign
 * in, create a project, configure the plot, specify requirements, save, reopen
 * and manage versions.
 */
import { expect, test } from "@playwright/test";

import { PASSWORD, uniqueEmail, watchConsole } from "./helpers";

test("a new user sets up a project and manages its versions", async ({ page }) => {
  const problems = watchConsole(page);
  const email = uniqueEmail("journey");

  // Register (signed-out visitors land on sign-in).
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.getByRole("link", { name: "Create an account" }).click();
  await page.getByLabel("Your name", { exact: true }).fill("Asha Rao");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();

  // New users see the empty state.
  await expect(page.getByRole("heading", { level: 1, name: "Welcome, Asha" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Start your first project" })).toBeVisible();
  await expect(page).toHaveTitle("Projects · ArchNova");

  // Create a project.
  await page.getByRole("button", { name: "+ New project" }).first().click();
  await page.getByLabel("Project name", { exact: true }).fill("Lake house");
  await page.getByLabel("Description (optional)", { exact: true }).fill("Corner plot near the lake");
  await page.getByRole("button", { name: "Create and set up the plot" }).click();

  // Configure the plot: 9 m × 15 m, front facing east, road in front, setbacks, two floors.
  await expect(page.getByRole("heading", { name: "Shape and size" })).toBeVisible();
  await page.getByRole("button", { name: "Save plot and floors" }).click();
  await expect(page.getByText("Please correct the highlighted fields.")).toBeVisible();
  await page.getByLabel("Width (frontage)", { exact: true }).fill("9");
  await page.getByLabel("Depth", { exact: true }).fill("15");
  await page.getByRole("radio", { name: "East", exact: true }).click();
  await expect(page.getByText("The front faces East.")).toBeVisible();
  await page.getByLabel("Road width", { exact: true }).fill("9");
  await page.getByLabel("Front", { exact: true }).fill("3");
  await page.getByLabel("Right side", { exact: true }).fill("1");
  await page.getByLabel("Rear", { exact: true }).fill("1.5");
  await page.getByLabel("Left side", { exact: true }).fill("1");
  await page.getByRole("button", { name: "More: Floors above ground (including ground)" }).click();
  await page.getByLabel("First floor height", { exact: true }).fill("3.1");
  await expect(page.getByRole("img", { name: /Plot preview, 135 m²/ })).toBeVisible();
  await page.getByRole("button", { name: "Save plot and floors" }).click();
  await expect(page.getByText("Plot and floors saved.")).toBeVisible();

  // Specify requirements.
  await page.getByRole("link", { name: "Next: requirements →" }).click();
  await expect(page.getByRole("heading", { name: "Bedrooms and bathrooms" })).toBeVisible();
  await page.getByRole("button", { name: "More: Bedrooms" }).click();
  await page.getByRole("button", { name: "More: Pooja room" }).click();
  await page.getByRole("radio", { name: "Open", exact: true }).click();
  await page.getByRole("button", { name: "Add a custom room" }).click();
  await page.getByLabel("Custom room 1 name", { exact: true }).fill("Home office");
  await page.getByLabel("Custom room 1 approximate area", { exact: true }).fill("10");
  await page.getByLabel("Notes for the design", { exact: true }).fill("One bedroom on the ground floor for my parents.");
  await page.getByRole("button", { name: "Save requirements" }).click();
  await expect(page.getByText("Requirements saved: 3 bed · 2 bath · 1 car · 2 other rooms.")).toBeVisible();

  // Save a first version from the workspace.
  await page.getByRole("link", { name: "Next: open the workspace →" }).click();
  await expect(page.getByRole("heading", { name: "Design tools" })).toBeVisible();
  await expect(page.getByText("Phase 5 · not built")).toBeVisible();
  await page.getByLabel("What changed (optional)", { exact: true }).fill("Plot and floors from the survey");
  await page.getByRole("button", { name: "Save version" }).click();
  await expect(page.getByText("Saved as version 1.")).toBeVisible();

  // Change the floors and save again.
  await page.getByRole("link", { name: "Plot & floors", exact: true }).click();
  await page.getByRole("button", { name: "More: Floors above ground (including ground)" }).click();
  await page.getByRole("button", { name: "Save plot and floors" }).click();
  await expect(page.getByText("Plot and floors saved.")).toBeVisible();
  await page.getByRole("link", { name: "Workspace", exact: true }).click();
  await page.getByRole("button", { name: "Save version" }).click();
  await expect(page.getByText("Saved as version 2.")).toBeVisible();

  // Reopen after a full reload: the session and the data persist.
  await page.reload();
  await page.getByRole("link", { name: "Projects", exact: true }).click();
  const card = page.getByTestId("project-card").filter({ hasText: "Lake house" }).first();
  await expect(card).toContainText("Design saved");
  await card.click();
  await expect(page.getByText("135 m² · perimeter 48 m")).toBeVisible();
  await expect(page.getByText("Front faces East.")).toBeVisible();
  await expect(page.getByText("3 bed · 2 bath · 1 car · 2 other rooms")).toBeVisible();
  await page.getByRole("link", { name: "Plot & floors", exact: true }).click();
  await expect(page.getByLabel("Width (frontage)", { exact: true })).toHaveValue("9");
  await expect(page.getByLabel("Rear", { exact: true })).toHaveValue("1.5");
  await expect(page.getByLabel("Second floor height", { exact: true })).toBeVisible();

  // Manage versions: inspect, restore version 1.
  await page.getByRole("link", { name: "History", exact: true }).click();
  await expect(page.getByText("2 versions, newest first.", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Details of version 1" }).click();
  await expect(page.getByText(/2 floors \(Ground floor, First floor\) · 0 rooms/)).toBeVisible();
  await page.getByRole("button", { name: "Restore version 1" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Restore", exact: true }).click();
  await expect(page.getByText("Version 1 restored as version 3.")).toBeVisible();
  await expect(page.getByText("3 versions, newest first.", { exact: false })).toBeVisible();

  // Edit, duplicate, delete.
  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await page.getByLabel("Project name", { exact: true }).fill("Lake house, revised");
  await page.getByRole("radio", { name: /^Active/ }).click();
  await page.getByRole("button", { name: "Save details" }).click();
  await expect(page.getByText("Project details saved.")).toBeVisible();
  await page.getByRole("button", { name: "Duplicate project" }).click();
  await expect(page.getByText("Lake house, revised (copy)").first()).toBeVisible();
  await page.getByRole("link", { name: "History", exact: true }).click();
  await expect(page.getByText("Duplicated", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await page.getByRole("button", { name: "Delete project" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete project" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Welcome, Asha" })).toBeVisible();
  const revised = page.getByTestId("project-card").filter({ hasText: "Lake house, revised" });
  await expect(revised.first()).toContainText("Active");
  await expect(page.getByTestId("project-card").filter({ hasText: "(copy)" })).toHaveCount(0);

  // Sign out.
  await page.getByRole("button", { name: "Sign out" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByText("You have signed out.")).toBeVisible();
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();

  expect(problems).toEqual([]);
});

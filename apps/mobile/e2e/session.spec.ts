import { expect, test } from "@playwright/test";

import { apiURL } from "../playwright.config";
import { createProjectViaApi, PASSWORD, registerViaApi, signIn, watchConsole } from "./helpers";

test("protected pages send signed-out visitors to sign in", async ({ page }) => {
  for (const path of ["/", "/account", "/projects/new", "/projects/00000000-0000-0000-0000-000000000000/plot"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  }
});

test("wrong credentials are refused without revealing which part was wrong", async ({ page, request }) => {
  const user = await registerViaApi(request, "creds");
  await page.goto("/sign-in");
  await page.getByLabel("Email", { exact: true }).fill(user.email);
  await page.getByLabel("Password", { exact: true }).fill("not the password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("That email and password do not match an account.")).toBeVisible();
});

test("the refresh token is kept per tab, rotated, and never in a cookie or localStorage", async ({ page, request, context }) => {
  const user = await registerViaApi(request, "storage");
  await signIn(page, user.email);
  const first = await page.evaluate(() => sessionStorage.getItem("archnova.refreshToken"));
  expect(first).toBeTruthy();
  expect(await page.evaluate(() => localStorage.length)).toBe(0);
  expect(await context.cookies()).toEqual([]);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: /^Welcome,/ })).toBeVisible();
  const second = await page.evaluate(() => sessionStorage.getItem("archnova.refreshToken"));
  expect(second).toBeTruthy();
  expect(second).not.toBe(first);
});

test("an ended session returns the user to sign in with an explanation", async ({ page, request }) => {
  const problems = watchConsole(page, [401]);
  const user = await registerViaApi(request, "expiry");
  const project = await createProjectViaApi(request, user, { name: "Expiring" });
  await signIn(page, user.email);

  // End every session from elsewhere (as "sign out everywhere" on another device would).
  const other = await request.post(`${apiURL}/auth/login`, { data: { email: user.email, password: PASSWORD } });
  const { tokens } = await other.json();
  expect((await request.post(`${apiURL}/auth/logout-all`, { headers: { Authorization: `Bearer ${tokens.accessToken}` } })).status()).toBe(204);

  // The next request fails, renewal fails, and the app explains.
  await page.getByTestId("project-card").filter({ hasText: project.name }).first().click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await expect(page.getByText("Your session has ended. Please sign in again.")).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem("archnova.refreshToken"))).toBeNull();
  // Only the expected 401s from the ended session; nothing else failed.
  expect(problems).toEqual([]);
});

test("users cannot open each other's projects", async ({ page, request }) => {
  const owner = await registerViaApi(request, "owner");
  const project = await createProjectViaApi(request, owner, { name: "Private plot" });
  const intruder = await registerViaApi(request, "intruder");
  await signIn(page, intruder.email);
  await page.goto(`/projects/${project.id}`);
  await expect(page.getByRole("heading", { name: "Project not found" })).toBeVisible();
  await expect(page.getByText("Private plot")).toHaveCount(0);
});

import { expect, test } from "@playwright/test";
import { PASSWORD, uniqueEmail } from "./site";

/** Runs against the real backend (see playwright.config.ts). */
test.describe("accounts", () => {
  test("sign up, see the account, sign out, sign back in", async ({ page }) => {
    const email = uniqueEmail("signup");
    await page.goto("/signup");
    await page.getByLabel("Your name").fill("Asha Rao");
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password").fill(PASSWORD);
    await page.getByRole("checkbox").check();
    await page.getByRole("button", { name: "Create account" }).click();

    await expect(page).toHaveURL(/\/account\?welcome=1$/);
    await expect(page.getByText("Welcome to ArchNova, Asha Rao.")).toBeVisible();
    await expect(page.getByText(email)).toBeVisible();

    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/\/login\?signedout=1$/);
    await page.goto("/account");
    await expect(page.getByText("You are not signed in.")).toBeVisible();

    await page.goto("/login");
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password").fill("not the right password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.locator("main").getByRole("alert")).toHaveText(/do not match an account/);

    await page.getByLabel("Password").fill(PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL("/account");
    await expect(page.getByText("Asha Rao")).toBeVisible();
  });

  test("tokens are only in HTTP-only cookies, and an expired access token is renewed", async ({ page, context }) => {
    await page.goto("/signup");
    await page.getByLabel("Your name").fill("Ravi");
    await page.getByLabel("Email address").fill(uniqueEmail("refresh"));
    await page.getByLabel("Password").fill(PASSWORD);
    await page.getByRole("checkbox").check();
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page).toHaveURL(/\/account/);

    const cookies = await context.cookies();
    const access = cookies.find((c) => c.name === "archnova_access");
    const refresh = cookies.find((c) => c.name === "archnova_refresh");
    expect(access?.httpOnly).toBe(true);
    expect(refresh?.httpOnly).toBe(true);
    expect(refresh?.path).toBe("/api/auth");
    expect(await page.evaluate(() => document.cookie)).not.toContain("archnova");

    // Drop the access token: the session endpoint must renew it from the refresh token.
    await context.clearCookies({ name: "archnova_access" });
    await page.goto("/account");
    await expect(page.getByText("Ravi", { exact: true })).toBeVisible();
    const renewed = (await context.cookies()).find((c) => c.name === "archnova_refresh");
    expect(renewed?.value).not.toBe(refresh?.value); // rotated
  });

  test("validation and duplicate email are explained", async ({ page, request, baseURL }) => {
    const email = uniqueEmail("dupe");
    const created = await request.post("/api/auth/register", {
      headers: { Origin: baseURL! },
      data: { email, password: PASSWORD, displayName: "First" },
    });
    expect(created.status()).toBe(201);

    await page.goto("/signup");
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page.getByText("Enter your name.")).toBeVisible();
    await expect(page.getByText("Please accept the terms to continue.")).toBeVisible();

    await page.getByLabel("Your name").fill("Second");
    await page.getByLabel("Email address").fill(email);
    await page.getByLabel("Password").fill(PASSWORD);
    await page.getByRole("checkbox").check();
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page.locator("main").getByRole("alert")).toContainText("already uses this email");
    await expect(page.locator("main").getByRole("alert").getByRole("link", { name: "Sign in" })).toBeVisible();

    await page.getByLabel("Email address").fill("not-an-email");
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page.getByText("Enter a valid email address.")).toBeVisible();
  });

  test("password reset request and an invalid reset link", async ({ page }) => {
    await page.goto("/forgot-password");
    await page.getByLabel("Email address").fill(uniqueEmail("reset"));
    await page.getByRole("button", { name: "Send reset link" }).click();
    await expect(page.locator("main").getByRole("status")).toContainText("If an account uses that address");

    await page.goto("/reset-password");
    await expect(page.locator("main").getByRole("alert")).toContainText("needs the link from your reset email");

    await page.goto("/reset-password?token=not-a-real-token");
    await page.getByLabel("New password", { exact: true }).fill(PASSWORD);
    await page.getByLabel("Confirm new password").fill(PASSWORD);
    await page.getByRole("button", { name: "Set new password" }).click();
    await expect(page.locator("main").getByRole("alert")).toContainText("invalid or has expired");
  });

  test("state-changing routes reject other origins", async ({ request }) => {
    for (const path of ["/api/auth/login", "/api/auth/register", "/api/auth/logout", "/api/contact"]) {
      const response = await request.post(path, { headers: { Origin: "https://attacker.example" }, data: {} });
      expect(response.status(), path).toBe(403);
    }
  });
});

test.describe("contact", () => {
  test("validates and sends a message", async ({ page }) => {
    await page.goto("/contact");
    await page.getByRole("button", { name: "Send message" }).click();
    await expect(page.getByText("Write at least 10 characters.")).toBeVisible();

    await page.getByLabel("Name").fill("Meera");
    await page.getByLabel("Email address").fill(uniqueEmail("contact"));
    await page.getByLabel("Topic").selectOption("early_access");
    await page.getByLabel("Message").fill("We have a 30 x 40 east-facing plot and would like to try ArchNova.");
    await page.getByRole("button", { name: "Send message" }).click();
    await expect(page.locator("main").getByRole("status")).toContainText("your message has been received");
  });
});

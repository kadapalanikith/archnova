import { expect, type APIRequestContext, type Page } from "@playwright/test";

import { apiURL } from "../playwright.config";

export const PASSWORD = "correct horse battery";

let counter = 0;
export function uniqueEmail(tag: string): string {
  counter += 1;
  return `${tag}-${Date.now()}-${process.pid}-${counter}@example.com`;
}

export type ApiUser = { email: string; accessToken: string; refreshToken: string };

/** Registers through the API directly (fast set-up for tests that are not about sign-up). */
export async function registerViaApi(request: APIRequestContext, tag: string, displayName = "Test Person"): Promise<ApiUser> {
  const email = uniqueEmail(tag);
  const response = await request.post(`${apiURL}/auth/register`, { data: { email, password: PASSWORD, displayName } });
  expect(response.status()).toBe(201);
  const body = await response.json();
  return { email, accessToken: body.tokens.accessToken, refreshToken: body.tokens.refreshToken };
}

export async function createProjectViaApi(request: APIRequestContext, user: ApiUser, data: { name: string; description?: string; status?: string }) {
  const headers = { Authorization: `Bearer ${user.accessToken}` };
  const response = await request.post(`${apiURL}/projects`, { data: { name: data.name, description: data.description ?? null }, headers });
  expect(response.status()).toBe(201);
  const project = await response.json();
  if (data.status) {
    const patched = await request.patch(`${apiURL}/projects/${project.id}`, { data: { status: data.status }, headers });
    expect(patched.status()).toBe(200);
  }
  return project as { id: string; name: string };
}

export async function signIn(page: Page, email: string, password = PASSWORD) {
  await page.goto("/sign-in");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Welcome,/ })).toBeVisible();
}

/**
 * Collects console errors, uncaught exceptions and unexpected failed
 * responses. Chrome logs every 4xx as "Failed to load resource"; those lines
 * are ignored here and the responses are checked instead: only the API's
 * documented "not set yet" answers (404 on /site and /requirements of a new
 * project) are expected.
 */
export function watchConsole(page: Page, allowStatus: number[] = []): string[] {
  const problems: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error" && !msg.text().startsWith("Failed to load resource")) problems.push(msg.text());
  });
  page.on("pageerror", (error) => problems.push(String(error)));
  page.on("response", (response) => {
    const status = response.status();
    if (status < 400 || allowStatus.includes(status)) return;
    const url = new URL(response.url());
    const notSetYet = status === 404 && /\/projects\/[^/]+\/(site|requirements)$/.test(url.pathname);
    if (!notSetYet) problems.push(`${status} ${response.request().method()} ${url.pathname}`);
  });
  return problems;
}

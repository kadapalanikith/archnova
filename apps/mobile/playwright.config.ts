import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

// This package is CommonJS (as Expo expects), so the config runs as CommonJS.
const here = __dirname;

/**
 * End-to-end tests: the exported web build of the app, served with
 * production-like headers, against a real API with its own throwaway database
 * (archnova_e2e_app). Requires PostgreSQL (pnpm infra:up). The web build is
 * exported as part of start-up, pointed at the test API.
 *
 * Uses the installed Google Chrome (channel "chrome").
 */
const WEB_PORT = 8202;
const API_PORT = 8102;
const backendDir = path.resolve(here, "../../backend");
const python = path.join(backendDir, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const databaseUrl =
  process.env.ARCHNOVA_E2E_APP_DATABASE_URL ?? "postgresql+psycopg://archnova:archnova@127.0.0.1:5433/archnova_e2e_app";

export const baseURL = `http://127.0.0.1:${WEB_PORT}`;
export const apiURL = `http://127.0.0.1:${API_PORT}/api/v1`;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 2 : 3,
  reporter: [["list"]],
  timeout: 90_000,
  expect: { timeout: 10_000 },
  use: { baseURL, channel: "chrome", trace: "retain-on-failure" },
  projects: [{ name: "chrome", use: { ...devices["Desktop Chrome"], channel: "chrome" } }],
  webServer: [
    {
      command: `"${python}" "${path.resolve(here, "../website/e2e/prepare_backend.py")}" && "${python}" -m uvicorn app.main:app --host 127.0.0.1 --port ${API_PORT}`,
      cwd: backendDir,
      url: `${apiURL}/health/ready`,
      env: {
        ARCHNOVA_ENV: "development",
        ARCHNOVA_DATABASE_URL: databaseUrl,
        ARCHNOVA_CORS_ORIGINS: baseURL,
        ARCHNOVA_APP_BASE_URL: "http://127.0.0.1:3100",
        ARCHNOVA_LOG_LEVEL: "WARNING",
      },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `pnpm exec expo export --platform web --output-dir dist && node scripts/serve-web.mjs --port ${WEB_PORT} --api ${apiURL}`,
      url: baseURL,
      env: { EXPO_PUBLIC_ARCHNOVA_API_URL: apiURL, EXPO_PUBLIC_ARCHNOVA_SITE_URL: "http://127.0.0.1:3100" },
      reuseExistingServer: false,
      timeout: 300_000,
    },
  ],
});

import { defineConfig, devices } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));

/**
 * End-to-end tests run the production build of the website against a real
 * backend with its own throwaway database (archnova_e2e), so they never touch
 * development data. Requires PostgreSQL from infrastructure/docker-compose.yml
 * (pnpm infra:up) and a prior `pnpm build`.
 *
 * Uses the installed Google Chrome (channel "chrome") rather than a
 * downloaded browser.
 */
const WEB_PORT = 3200;
const API_PORT = 8100;
const backendDir = path.resolve(here, "../../backend");
const python = path.join(backendDir, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const databaseUrl =
  process.env.ARCHNOVA_E2E_DATABASE_URL ?? "postgresql+psycopg://archnova:archnova@127.0.0.1:5433/archnova_e2e";

export const baseURL = `http://127.0.0.1:${WEB_PORT}`;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 2 : 4,
  reporter: [["list"]],
  timeout: 60_000,
  use: { baseURL, channel: "chrome", trace: "retain-on-failure" },
  projects: [{ name: "chrome", use: { ...devices["Desktop Chrome"], channel: "chrome" } }],
  webServer: [
    {
      command: `"${python}" "${path.resolve(here, "e2e/prepare_backend.py")}" && "${python}" -m uvicorn app.main:app --host 127.0.0.1 --port ${API_PORT}`,
      cwd: backendDir,
      url: `http://127.0.0.1:${API_PORT}/api/v1/health/ready`,
      env: {
        ARCHNOVA_ENV: "development",
        ARCHNOVA_DATABASE_URL: databaseUrl,
        ARCHNOVA_APP_BASE_URL: baseURL,
        ARCHNOVA_LOG_LEVEL: "WARNING",
      },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `pnpm exec next start --port ${WEB_PORT}`,
      url: baseURL,
      env: { ARCHNOVA_API_URL: `http://127.0.0.1:${API_PORT}/api/v1` },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});

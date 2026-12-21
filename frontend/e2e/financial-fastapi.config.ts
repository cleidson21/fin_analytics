import { defineConfig, devices } from "@playwright/test";

const webPort = Number(process.env.FIN_E2E_WEB_PORT || 31991);
export default defineConfig({
  testDir: ".",
  testMatch: ["financial-fastapi.spec.ts", "financial-d7-fastapi.spec.ts"],
  timeout: 120_000,
  retries: 0,
  workers: 1,
  reporter: "list",
  outputDir: process.env.FIN_E2E_ARTIFACTS || "../.financial-fastapi-results",
  use: {
    actionTimeout: 15_000,
    navigationTimeout: 30_000,
    baseURL: `http://127.0.0.1:${webPort}`,
    ...devices["Desktop Chrome"],
    headless: true,
    serviceWorkers: "block",
    trace: "retain-on-failure",
  },
});

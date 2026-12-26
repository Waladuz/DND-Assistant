import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 55_000,
  workers: 2,
  use: {
    baseURL: process.env.VTT_E2E_ORIGIN ?? "http://127.0.0.1:8081",
    channel: process.env.VTT_E2E_BROWSER,
    viewport: { width: 1440, height: 900 },
  },
});

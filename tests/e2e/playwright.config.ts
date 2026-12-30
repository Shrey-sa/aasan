import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  outputDir: "results",
  // A test that passes only sometimes must be fixed, so it gets no second chance.
  retries: 0,
  // One after another: a one-time code works only once.
  workers: 1,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  forbidOnly: true,
  reporter: "list",
  use: {
    baseURL: process.env.AASAN_URL ?? "http://localhost:3000",
    timezoneId: "Asia/Kolkata",
    locale: "en-IN",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "sign in", testMatch: "sign-in.setup.ts" },
    { name: "chromium", dependencies: ["sign in"] },
  ],
});

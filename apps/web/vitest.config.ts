import { fileURLToPath } from "node:url";

import { storybookTest } from "@storybook/addon-vitest/vitest-plugin";
import { playwright } from "@vitest/browser-playwright";
import { defineConfig } from "vitest/config";

const here = (path: string) => fileURLToPath(new URL(path, import.meta.url));

export default defineConfig({
  test: {
    projects: [
      {
        resolve: { alias: { "@": here("./src") } },
        test: { name: "unit", include: ["{src,tests}/**/*.test.{ts,tsx}"] },
      },
      {
        // Every story is opened in a real browser and checked for accessibility.
        plugins: [storybookTest({ configDir: here("./.storybook") })],
        // Prepared before the first test. Found during a run, it would bring a second React.
        optimizeDeps: { include: ["next/error"] },
        test: {
          name: "storybook",
          testTimeout: 60_000, // The first page is slow to open on a busy laptop.
          browser: {
            enabled: true,
            headless: true,
            provider: playwright(),
            instances: [{ browser: "chromium" }],
          },
        },
      },
    ],
  },
});

import "../src/styles/fonts";
import "../src/styles/globals.css";

import type { Preview } from "@storybook/nextjs-vite";

const preview: Preview = {
  parameters: {
    // An accessibility problem fails the checks, like any other test.
    a11y: { test: "error" },
    nextjs: { appDirectory: true },
    backgrounds: { disabled: true },
  },
};

export default preview;

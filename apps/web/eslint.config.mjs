import next from "@next/eslint-plugin-next";
import reactHooks from "eslint-plugin-react-hooks";
import storybook from "eslint-plugin-storybook";
import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";

// Which folders a folder may not use. Dependencies point one way:
// app -> features -> components and lib.
const mayNotUse = (from, ...folders) => ({
  files: [`src/${from}/**`],
  ignores: ["**/*.test.*"],
  rules: {
    "no-restricted-imports": [
      "error",
      {
        patterns: folders.map((folder) => ({
          group: [`@/${folder}/*`, `../${folder}/*`],
          message: `src/${from} must not depend on src/${folder}.`,
        })),
      },
    ],
  },
});

export default defineConfig(
  globalIgnores([".next/", "next-env.d.ts", "storybook-static/"]),
  tseslint.configs.strict,
  next.configs["core-web-vitals"],
  reactHooks.configs.flat.recommended,
  storybook.configs["flat/recommended"],
  mayNotUse("components", "app", "features", "lib"),
  mayNotUse("lib", "app", "features", "components"),
  mayNotUse("features", "app"),
);

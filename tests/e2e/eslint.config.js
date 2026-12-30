import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig(globalIgnores(["results/", "eslint.config.js"]), {
  files: ["*.ts"],
  // A forgotten "await" is the most common mistake in these tests. These rules find it.
  extends: [tseslint.configs.strictTypeChecked],
  languageOptions: { parserOptions: { projectService: true } },
});

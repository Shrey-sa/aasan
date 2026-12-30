import { AxeBuilder } from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

import { type SampleRole, sessionOf } from "./people";

const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function expectNoViolations(page: Page, address: string) {
  await page.goto(address);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(
    violations.map(({ id, nodes }) => `${address}: ${id} at ${String(nodes[0]?.target)}`),
  ).toEqual([]);
}

test.describe("main pages pass accessibility checks", () => {
  test("everybody", async ({ page, request }) => {
    const { items } = (await (await request.get("/api/v1/events")).json()) as {
      items: { id: string }[];
    };
    await expectNoViolations(page, "/");
    await expectNoViolations(page, "/?category=music&page=2");
    await expectNoViolations(page, `/events/${items[0]?.id ?? ""}`);
    await expectNoViolations(page, "/no-such-page");
  });

  const pages: Record<Exclude<SampleRole, "customer">, string[]> = {
    organiser: [
      "/no-access",
      "/account",
      "/account/organiser",
      "/organiser/events",
      "/organiser/events/new",
      "/organiser/venues",
    ],
    admin: ["/admin/organisers", "/account/organiser"],
  };
  for (const role of ["organiser", "admin"] as const) {
    test.describe(role, () => {
      test.use({ storageState: sessionOf(role) });
      test(role, async ({ page }) => {
        for (const address of pages[role]) await expectNoViolations(page, address);
      });
    });
  }
});

import { expect, test } from "@playwright/test";

import { emailOf, fillInCode, fillInPassword, type SampleRole, sessionOf } from "./people";

const ROLES: SampleRole[] = ["organiser", "admin"];

for (const role of ROLES) {
  test(`${role} signs in with a password and a one-time code`, async ({ page }) => {
    await page.goto("/account");
    await fillInPassword(page, emailOf(role));

    // The password alone opens nothing.
    await expect(page.locator("#otp")).toBeVisible();
    const cookies = await page.context().cookies();
    expect(cookies.map(({ name }) => name)).not.toContain("aasan_session");

    await fillInCode(page);
    await expect(page).toHaveURL("/account");
    await expect(page.getByText(emailOf(role))).toBeVisible();
    await page.context().storageState({ path: sessionOf(role) });
  });
}

import { expect, test } from "@playwright/test";

import { emailOf, fillInPassword } from "./people";

test("customer signs in, browses and signs out", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Sign in" }).click();
  await fillInPassword(page, emailOf("customer"));
  await expect(page.getByRole("link", { name: "Chitra Customer" })).toBeVisible();

  await test.step("The session is out of reach for scripts on the page", async () => {
    expect(await page.evaluate(() => document.cookie)).not.toContain("aasan_session");
  });

  await test.step("Browse: filter the list, open an event and come back", async () => {
    await page.goto("/?category=theatre&city=Mumbai");
    const events = page.getByRole("main").getByRole("link", { name: "The Last Tram" });
    await events.first().click();
    await expect(page.getByRole("heading", { level: 1, name: "The Last Tram" })).toBeVisible();
    await expect(page.getByText("Ninety minutes in one act.")).toBeVisible();
    await page.goBack();
    await expect(page).toHaveURL("/?category=theatre&city=Mumbai");
  });

  await test.step("Areas of other people stay closed", async () => {
    for (const address of ["/admin/organisers", "/organiser/events"]) {
      await page.goto(address);
      await expect(page).toHaveURL("/no-access");
    }
  });

  await test.step("Signing out ends the session", async () => {
    await page.goto("/account");
    await page.getByRole("button", { name: "Sign out", exact: true }).click();
    await expect(page.getByRole("link", { name: "Sign in" })).toBeVisible();
    await page.goto("/account");
    await expect(page.locator("#username")).toBeVisible();
  });
});

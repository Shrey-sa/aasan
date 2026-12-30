import { expect, test } from "@playwright/test";

import { fillInPassword, register, sessionOf, setUpCodes } from "./people";

const inDays = (days: number) =>
  new Date(Date.now() + days * 86_400_000).toISOString().slice(0, 10);

test("organiser applies, admin approves, organiser publishes", async ({ page, browser }) => {
  const run = Date.now().toString(36);
  const email = `ravi-${run}@aasan.example`;
  const name = `Test Organiser ${run}`;
  const title = `Test Event ${run}`;
  const day = inDays(50);

  await test.step("Apply", async () => {
    await register(page, "Ravi", email);
    await page.goto("/account");
    await page.getByRole("link", { name: "Become an organiser" }).click();
    await page.getByLabel("Name of your organisation").fill(name);
    await page.getByRole("button", { name: "Apply" }).click();
    await expect(page.getByRole("heading", { name: "We have your application" })).toBeVisible();
  });

  await test.step("The admin approves", async () => {
    const context = await browser.newContext({ storageState: sessionOf("admin") });
    const admin = await context.newPage();
    await admin.goto("/admin/organisers");
    await admin.getByRole("button", { name: `Approve ${name}` }).click();
    await admin.getByRole("dialog").getByRole("button", { name: "Approve" }).click();
    await expect(admin.getByRole("cell", { name, exact: true })).toBeHidden();
    await context.close();
  });

  await test.step("The new role needs a one-time code", async () => {
    await page.goto("/organiser/venues");
    if (await page.locator("#password").isVisible()) await fillInPassword(page, email);
    await setUpCodes(page);
    await expect(page).toHaveURL("/organiser/venues");
  });

  await test.step("Add a venue and publish an event", async () => {
    await page.getByLabel("Name").fill("Test Hall");
    await page.getByLabel("City").fill("Jaipur");
    await expect(page.getByLabel("Time zone")).toHaveValue("Asia/Kolkata");
    await page.getByRole("button", { name: "Add venue" }).click();
    await expect(page.getByRole("cell", { name: "Test Hall" })).toBeVisible();

    await page.goto("/organiser/events/new");
    await page.getByLabel("Title").fill(title);
    await page.getByLabel("Description").fill("Made by a test, which cancels it at the end.");
    await page.getByLabel("Kind of event").selectOption("Music");
    await page.getByLabel("Venue").selectOption("Test Hall, Jaipur");
    await page.getByLabel("Starts").fill(`${day}T19:30`);
    await page.getByLabel("Sales open").fill(`${inDays(1)}T10:00`);
    await page.getByRole("button", { name: "Save draft" }).click();
    await expect(page.getByText("Draft", { exact: true })).toBeVisible();
  });

  const address = `/events/${page.url().split("/").at(-1) ?? ""}`;
  const visitor = await (await browser.newContext()).newPage();

  await test.step("A draft is invisible to everybody else", async () => {
    expect((await visitor.goto(address))?.status()).toBe(404);
  });

  await test.step("After publishing, everybody finds it", async () => {
    await page.getByRole("button", { name: "Publish" }).click();
    await page.getByRole("button", { name: "Publish event" }).click();
    await expect(page.getByRole("link", { name: "See its page" })).toBeVisible();

    await visitor.goto(`/?date=${day}`);
    await visitor.getByRole("link", { name: title }).first().click();
    await expect(visitor).toHaveURL(address);
    await expect(visitor.getByText(/7:30 pm/).first()).toBeVisible();
  });

  await test.step("After cancelling, nobody does", async () => {
    await page.getByRole("button", { name: "Cancel event" }).click();
    await page.getByRole("button", { name: "Cancel this event" }).click();
    await expect(page.getByText("can no longer change")).toBeVisible();
    expect((await visitor.goto(address))?.status()).toBe(404);
  });

  await visitor.context().close();
});

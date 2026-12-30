import { createHmac } from "node:crypto";

import { expect, type Page } from "@playwright/test";

export const PASSWORD = "local-only-password";
const SAMPLE_KEY = "aasan-sample-accounts"; // The same as in sample_accounts.py.
const CODE_MS = 30_000;

export type SampleRole = "customer" | "organiser" | "admin";
export const emailOf = (role: SampleRole) => `${role}@aasan.example`;

/** Where the setup keeps the session of each sample account, so that they sign in once. */
export const sessionOf = (role: SampleRole) => `results/session-${role}.json`;

/** What an authenticator app would show now (RFC 6238). */
function oneTimeCode(key: string): string {
  const step = Buffer.alloc(8);
  step.writeBigUInt64BE(BigInt(Math.floor(Date.now() / CODE_MS)));
  const digest = createHmac("sha1", key).update(step).digest();
  const start = digest.readUInt8(digest.length - 1) & 0xf;
  const number = digest.readUInt32BE(start) & 0x7fffffff;
  return String(number % 1_000_000).padStart(6, "0");
}

export async function fillInPassword(page: Page, email: string) {
  await page.locator("#username").fill(email);
  await page.locator("#password").fill(PASSWORD);
  await page.locator("[type=submit]").click();
}

/** Type a code. If it was used a moment ago, wait for the next one, as a person would. */
export async function fillInCode(page: Page, key = SAMPLE_KEY) {
  const field = page.locator("#otp");
  await field.fill(oneTimeCode(key));
  await page.locator("[type=submit]").click();
  const isRefused = page.getByText("Invalid authenticator code");
  await expect(isRefused.or(page.getByRole("link", { name: "Aasan", exact: true }))).toBeVisible();
  if (!(await isRefused.isVisible())) return;

  await page.waitForTimeout(CODE_MS - (Date.now() % CODE_MS) + 1_000);
  await field.fill(oneTimeCode(key));
  await page.locator("[type=submit]").click();
}

/** Create an account on Keycloak's own page. */
export async function register(page: Page, firstName: string, email: string) {
  await page.goto("/");
  await page.getByRole("link", { name: "Sign in" }).click();
  await page.getByRole("link", { name: "Register" }).click();
  await page.locator("#email").fill(email);
  await page.locator("#firstName").fill(firstName);
  await page.locator("#lastName").fill("Test");
  await page.locator("#password").fill(PASSWORD);
  await page.locator("#password-confirm").fill(PASSWORD);
  await page.locator("[type=submit]").click();
  await expect(page.getByRole("link", { name: `${firstName} Test` })).toBeVisible();
}

/** Connect an authenticator app, which Keycloak asks for once. */
export async function setUpCodes(page: Page) {
  await expect(page.getByRole("heading", { name: "Mobile Authenticator Setup" })).toBeVisible();
  const key = await page.locator("#totpSecret").inputValue();
  await page.locator("#totp").fill(oneTimeCode(key));
  await page.locator("#userLabel").fill("phone");
  await page.locator("[type=submit]").click();
}

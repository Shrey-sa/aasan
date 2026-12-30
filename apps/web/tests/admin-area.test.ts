import { afterEach, expect, it, vi } from "vitest";

import ApplicationsPage from "@/app/(column)/admin/organisers/page";

vi.mock("server-only", () => ({}));
vi.mock("react", async (original) => ({
  ...(await original<typeof import("react")>()),
  cache: <T>(fn: T) => fn,
}));
vi.mock("next/headers", () => ({ cookies: async () => ({ get: () => ({ value: "secret" }) }) }));
vi.mock("next/navigation", () => ({
  redirect: (address: string) => {
    throw new Error(`redirect:${address}`);
  },
}));

afterEach(() => vi.unstubAllGlobals());

it("shows forbidden page to customers in admin area, without asking for admin data", async () => {
  const asked: string[] = [];
  vi.stubGlobal("fetch", async (request: Request) => {
    asked.push(new URL(request.url).pathname);
    return Response.json({ display_name: "Asha", roles: ["customer"], organiser: null });
  });

  const visit = ApplicationsPage({ searchParams: Promise.resolve({}) });

  await expect(visit).rejects.toThrow("redirect:/no-access");
  expect(asked).toEqual(["/api/v1/me"]);
});

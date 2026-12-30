import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getCurrentUser, requireUser } from "./session";

const browserCookies = vi.hoisted(() => new Map<string, string>());

vi.mock("server-only", () => ({}));
vi.mock("react", async (original) => ({
  ...(await original<typeof import("react")>()),
  cache: <T>(fn: T) => fn, // Only works while React renders a page.
}));
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (name: string) =>
      browserCookies.has(name) ? { name, value: browserCookies.get(name) } : undefined,
  }),
}));
vi.mock("next/navigation", () => ({
  redirect: (address: string) => {
    throw new Error(`redirect:${address}`);
  },
}));

const ravi = {
  user_id: "1",
  email: "ravi@example.com",
  display_name: "Ravi",
  roles: ["customer"],
  csrf_token: "token",
  organiser: null,
};

const fetch = vi.fn<typeof globalThis.fetch>();

beforeEach(() => {
  vi.stubEnv("AASAN_API_URL", "http://api:8000");
  vi.stubGlobal("fetch", fetch);
  browserCookies.set("aasan_session", "secret").set("something_else", "private");
  fetch.mockResolvedValue(Response.json(ravi));
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  browserCookies.clear();
  fetch.mockReset();
});

describe("getCurrentUser", () => {
  it("asks the API, and passes on only the session cookie", async () => {
    await expect(getCurrentUser()).resolves.toEqual(ravi);

    const request = fetch.mock.calls[0]?.[0] as Request;
    expect(request.url).toBe("http://api:8000/api/v1/me");
    expect(request.headers.get("Cookie")).toBe("aasan_session=secret");
  });

  it("does not ask the API when there is no session", async () => {
    browserCookies.delete("aasan_session");
    await expect(getCurrentUser()).resolves.toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("treats an ended session as signed out", async () => {
    fetch.mockResolvedValue(
      Response.json(
        { error: { code: "not_signed_in", message: "Please sign in.", request_id: "r" } },
        { status: 401 },
      ),
    );
    await expect(getCurrentUser()).resolves.toBeNull();
  });

  it("does not mistake a broken API for a signed-out visitor", async () => {
    fetch.mockRejectedValue(new TypeError("fetch failed"));
    await expect(getCurrentUser()).rejects.toMatchObject({ code: "unreachable" });
  });
});

describe("requireUser", () => {
  it("redirects signed-out visitors to sign-in", async () => {
    browserCookies.clear();
    await expect(requireUser("/organiser/events?page=2")).rejects.toThrow(
      "redirect:/api/v1/auth/login?return_to=%2Forganiser%2Fevents%3Fpage%3D2",
    );
  });

  it("sends people without the role to the no-access page", async () => {
    await expect(requireUser("/admin", "admin")).rejects.toThrow("redirect:/no-access");
  });

  it("returns the user when they may enter", async () => {
    await expect(requireUser("/account")).resolves.toEqual(ravi);
    fetch.mockResolvedValue(Response.json({ ...ravi, roles: ["customer", "admin"] }));
    await expect(requireUser("/admin", "admin")).resolves.toMatchObject({ display_name: "Ravi" });
  });
});

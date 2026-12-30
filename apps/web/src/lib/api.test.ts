import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, createBrowserApi, read } from "./api";

function answer(status: number, body: unknown, headers: Record<string, string> = {}) {
  return vi.fn<typeof fetch>(async () =>
    typeof body === "string"
      ? new Response(body, { status, headers: { "Content-Type": "text/html", ...headers } })
      : Response.json(body, { status, headers }),
  );
}

const sent = (fetch: ReturnType<typeof answer>) => fetch.mock.calls[0]?.[0] as Request;

afterEach(() => vi.unstubAllGlobals());

describe("createBrowserApi", () => {
  it("sends CSRF token on changes", async () => {
    const fetch = answer(200, {});
    const api = createBrowserApi({ csrfToken: "token-1", fetch, baseUrl: "http://aasan.test" });

    await api.POST("/api/v1/organisers", { body: { name: "Blue Frog" } });
    expect(sent(fetch).headers.get("X-CSRF-Token")).toBe("token-1");
    fetch.mockClear();

    await api.PATCH("/api/v1/organiser/events/{event_id}", {
      params: { path: { event_id: "1" } },
      body: { title: "New title" },
    });
    expect(sent(fetch).headers.get("X-CSRF-Token")).toBe("token-1");
    fetch.mockClear();

    await api.GET("/api/v1/events");
    expect(sent(fetch).headers.has("X-CSRF-Token")).toBe(false);
  });
});

describe("read", () => {
  const events = (fetch: typeof globalThis.fetch) =>
    createBrowserApi({ csrfToken: null, fetch, baseUrl: "http://aasan.test" }).GET(
      "/api/v1/events",
    );

  it("returns the data of a good answer", async () => {
    const page = { items: [], page: 1, page_size: 12, total: 0 };
    await expect(read(events(answer(200, page)))).resolves.toEqual(page);
  });

  it("turns our error format into an ApiError", async () => {
    const error = {
      code: "invalid_input",
      message: "Some of the details are not valid.",
      request_id: "req-1",
      fields: { city: "Too short" },
    };
    const problem = await read(events(answer(422, { error }))).catch((e: unknown) => e);

    expect(problem).toBeInstanceOf(ApiError);
    expect(problem).toMatchObject({
      status: 422,
      code: "invalid_input",
      requestId: "req-1",
      fields: { city: "Too short" },
    });
  });

  it("copes with an answer that is not ours, such as a proxy's error page", async () => {
    const page = answer(502, "<h1>Bad gateway</h1>", { "X-Request-ID": "req-2" });
    await expect(read(events(page))).rejects.toMatchObject({
      status: 502,
      code: "unexpected",
      requestId: "req-2",
    });
  });

  it("reports a server that cannot be reached", async () => {
    const down = vi.fn<typeof fetch>(async () => {
      throw new TypeError("fetch failed");
    });
    await expect(read(events(down))).rejects.toMatchObject({ status: 0, code: "unreachable" });
  });
});

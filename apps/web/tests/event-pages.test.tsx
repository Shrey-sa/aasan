import type { ReactNode } from "react";
import { renderToReadableStream } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import HomePage from "@/app/(column)/page";
import EventPage from "@/app/events/[id]/page";

vi.mock("server-only", () => ({}));
vi.mock("next/headers", () => ({ cookies: async () => ({ get: () => undefined }) }));
vi.mock("next/error", () => ({
  catchError: () =>
    function Boundary({ children }: { children: ReactNode }) {
      return children;
    },
}));
vi.mock("next/navigation", () => ({
  useRouter: () => ({}),
  notFound: () => {
    throw new Error("not found");
  },
}));

const event = {
  id: "1",
  title: "Three Sitars, One Night",
  category: "music",
  venue: { name: "Kaveri Hall", city: "Bengaluru", timezone: "Asia/Kolkata" },
  starts_at: "2027-02-14T14:00:00Z",
  starts_at_local: "2027-02-14T19:30:00",
  sales_open_at: "2027-01-15T04:30:00Z",
};

/** What the API answers, by the last part of its address. */
let answers: Record<string, () => Response | Promise<Response>>;
let asked: URL[];

const list = (...items: unknown[]) =>
  Response.json({ items, page: 1, page_size: 12, total: items.length });

beforeEach(() => {
  asked = [];
  answers = {
    events: () => list(event),
    days: () => Response.json([{ date: "2027-02-14", count: 1 }]),
    cities: () => Response.json(["Bengaluru"]),
    "1": () => Response.json({ ...event, description: "<script>alert(1)</script>\nSecond line" }),
  };
  vi.stubGlobal("fetch", async (request: Request) => {
    const url = new URL(request.url);
    asked.push(url);
    const answer = answers[url.pathname.split("/").at(-1) ?? ""];
    return (
      answer?.() ??
      Response.json({ error: { code: "not_found", message: "", request_id: "" } }, { status: 404 })
    );
  });
});

afterEach(() => vi.unstubAllGlobals());

type Reader = ReadableStreamDefaultReader<Uint8Array>;

/** Everything that arrives until the server has nothing more to send for a moment. */
async function readUntilPause(reader: Reader): Promise<string> {
  const decoder = new TextDecoder();
  let html = "";
  for (;;) {
    const pause = new Promise<null>((resolve) => setTimeout(resolve, 50, null));
    const part = await Promise.race([reader.read(), pause]);
    if (!part || part.done) return html;
    html += decoder.decode(part.value, { stream: true });
  }
}

async function firstHtml(page: ReactNode): Promise<string> {
  return readUntilPause((await renderToReadableStream(page)).getReader());
}

const home = (typed = {}) => <HomePage searchParams={Promise.resolve(typed)} />;
const eventPage = (id: string) => <EventPage params={Promise.resolve({ id })} />;

describe("event list", () => {
  it("lists events without JavaScript", async () => {
    // Slow enough that the server would send a loading screen first, if there were one.
    answers.events = () => new Promise((resolve) => setTimeout(resolve, 200, list(event)));
    const html = await firstHtml(home());
    expect(html).toContain("Three Sitars, One Night");
    expect(html).toContain('href="/events/1"');
    // Content in a hidden element would need JavaScript to appear.
    expect(html).not.toContain("<template");
  });

  it("asks the API for exactly what the address says", async () => {
    await firstHtml(home({ city: "Bengaluru", date: "2027-02-14", category: "opera", page: "2" }));
    const query = asked.find(({ pathname }) => pathname.endsWith("/events"))?.search;
    expect(query).toBe("?city=Bengaluru&date=2027-02-14&page=2");
  });

  it("empty results explain what to do", async () => {
    answers.events = () => list();
    expect(await firstHtml(home({ city: "Agra" }))).toMatch(/Nothing matches.*Clear filters/s);
    expect(await firstHtml(home())).toContain("Nothing is on yet");
  });
});

describe("event page", () => {
  it("shows script tags as text", async () => {
    const html = await firstHtml(eventPage("1"));
    expect(html).toContain("&lt;script&gt;alert(1)&lt;/script&gt;");
    expect(html).not.toContain("<script>alert");
  });

  it("does not wait for the other events", async () => {
    let release = () => {};
    answers.events = () =>
      new Promise((resolve) => {
        release = () => resolve(list(event, { ...event, id: "2", title: "Nobody Asked" }));
      });

    const stream = await renderToReadableStream(eventPage("1"));
    const [now, later] = stream.tee();
    const first = await readUntilPause(now.getReader());
    expect(first).toContain("Three Sitars, One Night");
    expect(first).toContain("Loading other events");
    expect(first).not.toContain("Nobody Asked");

    release();
    const rest = await new Response(later).text();
    expect(rest).toContain("Nobody Asked");
    expect(rest, "the event is not listed under itself").not.toContain('href="/events/1"');
  });

  it("answers that an unknown event does not exist", async () => {
    await expect(firstHtml(eventPage("2"))).rejects.toThrow("not found");
  });
});

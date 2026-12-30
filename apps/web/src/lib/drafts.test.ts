import { beforeEach, describe, expect, it, vi } from "vitest";

import { keepDraft, takeDraft } from "./drafts";

const stored = new Map<string, string>();

beforeEach(() => {
  stored.clear();
  vi.stubGlobal("sessionStorage", {
    get length() {
      return stored.size;
    },
    key: (i: number) => [...stored.keys()][i] ?? null,
    getItem: (key: string) => stored.get(key) ?? null,
    setItem: (key: string, value: string) => stored.set(key, value),
    removeItem: (key: string) => stored.delete(key),
  });
});

const ravi = { userId: "ravi", form: "new-event" };

describe("drafts", () => {
  it("gives a draft back once", () => {
    keepDraft(ravi, { title: "Typed" });
    expect(takeDraft(ravi)).toEqual({ title: "Typed" });
    expect(takeDraft(ravi)).toBeNull();
  });

  it("never shows one person's text to another on the same computer", () => {
    keepDraft(ravi, { title: "Private" });
    expect(takeDraft({ ...ravi, userId: "meera" })).toBeNull();
    // It is gone, not only hidden.
    expect(stored.size).toBe(0);
  });

  it("keeps the drafts of different forms apart", () => {
    keepDraft(ravi, { title: "New" });
    expect(takeDraft({ ...ravi, form: "event-1" })).toBeNull();
    expect(takeDraft(ravi)).toEqual({ title: "New" });
  });

  it("works without storage, which some browsers block", () => {
    vi.stubGlobal("sessionStorage", undefined);
    expect(() => keepDraft(ravi, { title: "x" })).not.toThrow();
    expect(takeDraft(ravi)).toBeNull();
  });
});

import { describe, expect, it } from "vitest";

import { type EventFilters, filtersFrom, hrefFor } from "./event-filters";

describe("filtersFrom", () => {
  it("reads the filters from the web address", () => {
    const typed = { city: "Mumbai", category: "music", date: "2027-02-14", page: "2" };
    expect(filtersFrom(typed)).toEqual({ ...typed, page: 2 });
  });

  it("ignores what nobody could have chosen, instead of showing an error", () => {
    const typed = { city: "M", category: "opera", date: "2027-02-30", page: "-1", other: "x" };
    expect(filtersFrom(typed)).toEqual({ page: 1 });
    expect(filtersFrom({ city: ["Mumbai", "Delhi"], date: "14-02-2027" })).toEqual({ page: 1 });
    expect(filtersFrom({ city: "", category: "", date: "" })).toEqual({ page: 1 });
    expect(filtersFrom({ city: "x".repeat(81) })).toEqual({ page: 1 });
    expect(filtersFrom({ city: "Mum\u0000bai" })).toEqual({ page: 1 });
  });
});

describe("hrefFor", () => {
  const filters: EventFilters = {
    city: "New Delhi",
    category: "music",
    date: "2027-02-14",
    page: 3,
  };

  it("makes an address that can be shared", () => {
    expect(hrefFor(filters)).toBe("/?city=New+Delhi&category=music&date=2027-02-14&page=3");
    expect(filtersFrom(Object.fromEntries(new URLSearchParams(hrefFor(filters).slice(2))))).toEqual(
      filters,
    );
  });

  it("changing a filter returns to page 1", () => {
    expect(hrefFor(filters, { date: "2027-02-15" })).toBe(
      "/?city=New+Delhi&category=music&date=2027-02-15",
    );
    expect(hrefFor(filters, { date: undefined })).toBe("/?city=New+Delhi&category=music");
  });

  it("changing the page keeps the filters", () => {
    expect(hrefFor(filters, { page: 4 })).toContain("date=2027-02-14&page=4");
    expect(hrefFor({ page: 2 }, { page: 1 })).toBe("/");
  });
});

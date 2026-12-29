import { describe, expect, it } from "vitest";

import { pageCount, pageNumber } from "./paging";

describe("pageNumber", () => {
  it("reads the page from the web address", () => expect(pageNumber("3")).toBe(3));

  it.each([undefined, "", "0", "-1", "1.5", "two", "99999999999", ["2", "3"]])(
    "opens page 1 for %j, which people may have typed",
    (typed) => expect(pageNumber(typed)).toBe(1),
  );
});

describe("pageCount", () => {
  it("counts a last page that is not full", () => {
    expect(pageCount({ total: 25, page_size: 12 })).toBe(3);
    expect(pageCount({ total: 24, page_size: 12 })).toBe(2);
    expect(pageCount({ total: 0, page_size: 12 })).toBe(0);
  });
});

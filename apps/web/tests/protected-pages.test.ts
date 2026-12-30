import { globSync, readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

const AREAS = { account: "", organiser: ', "organiser"', admin: ', "admin"' };

describe.each(Object.entries(AREAS))("pages under /%s", (area, role) => {
  const pages = globSync(`src/app/**/${area}/**/page.tsx`);

  it("exist", () => expect(pages).not.toHaveLength(0));

  // A layout is not enough: Next.js keeps it while people move between its pages,
  // so a check there would run only once.
  it.each(pages)("%s checks the visitor itself", (page) => {
    expect(readFileSync(page, "utf8")).toMatch(new RegExp(`await requireUser\\([^)]*${role}\\)`));
  });
});

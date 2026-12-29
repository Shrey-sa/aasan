import { describe, expect, it } from "vitest";

import { venueTime } from "./time";

describe("venueTime", () => {
  it("shows the time on the clock at the venue, wherever the reader is", () => {
    expect(venueTime("2027-02-14T19:30:00")).toBe("Sun 14 Feb, 7:30 pm");
    expect(venueTime("2027-03-01T00:05:00")).toBe("Mon 1 Mar, 12:05 am");
  });
});

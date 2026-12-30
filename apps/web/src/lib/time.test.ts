import { describe, expect, it } from "vitest";

import { calendarDay, timeAt, venueTime, zoneName } from "./time";

describe("venueTime", () => {
  it("shows the time on the clock at the venue, wherever the reader is", () => {
    expect(venueTime("2027-02-14T19:30:00")).toBe("Sun 14 Feb, 7:30 pm");
    expect(venueTime("2027-03-01T00:05:00")).toBe("Mon 1 Mar, 12:05 am");
  });
});

describe("timeAt", () => {
  it("shows a real moment as the clock at the venue shows it", () => {
    expect(timeAt("2027-01-15T04:30:00Z", "Asia/Kolkata")).toBe("Fri 15 Jan, 10:00 am");
    expect(timeAt("2027-07-15T18:30:00Z", "Europe/London")).toBe("Thu 15 Jul, 7:30 pm");
  });
});

describe("zoneName", () => {
  it.each([
    ["2027-02-14T14:00:00Z", "Asia/Kolkata", "IST"],
    ["2027-02-14T14:00:00Z", "Europe/London", "GMT"],
    ["2027-07-14T14:00:00Z", "Europe/London", "BST"],
    ["2027-02-14T14:00:00Z", "America/New_York", "EST"],
    ["2027-02-14T14:00:00Z", "Australia/Sydney", "AEDT"],
    ["2027-02-14T14:00:00Z", "Asia/Kathmandu", "GMT+5:45"],
  ])("at %s in %s is %s", (moment, timezone, name) => {
    expect(zoneName(moment, timezone)).toBe(name);
  });
});

describe("calendarDay", () => {
  it("names a day in full and in parts", () => {
    expect(calendarDay("2027-02-14")).toEqual({
      weekday: "Sun",
      day: "14",
      month: "Feb",
      full: "Sunday 14 February 2027",
    });
  });
});

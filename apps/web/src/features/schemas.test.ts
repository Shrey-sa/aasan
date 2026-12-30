import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import { eventSchema } from "./events/event-schema";
import { applicationSchema, rejectionSchema } from "./organisers/schemas";
import { venueSchema } from "./venues/venue-schema";

type Limits = { minLength?: number; maxLength?: number };
const api = JSON.parse(readFileSync("../../packages/contracts/openapi.json", "utf8")) as {
  components: {
    schemas: Record<string, { required: string[]; properties: Record<string, Limits> }>;
  };
};

const event = {
  venue_id: "0b8f2f0e-5c43-4b52-9a55-2f1d7f4d5a10",
  title: "Three Sitars, One Night",
  description: "Three players share one stage.",
  category: "music",
  starts_at_local: "2027-02-14T19:30",
  sales_open_at_local: "2027-01-15T10:00",
};
const venue = { name: "Kaveri Hall", city: "Bengaluru", timezone: "Asia/Kolkata" };

// If somebody changes a limit in the API, this fails until the forms agree again.
describe.each([
  { name: "EventDraft", schema: eventSchema, valid: event },
  { name: "NewVenue", schema: venueSchema, valid: venue },
  { name: "Application", schema: applicationSchema, valid: { name: "Blue Frog Nights" } },
  { name: "Rejection", schema: rejectionSchema, valid: { reason: "Please use your full name" } },
])("limits match the API: $name", ({ name, schema, valid }) => {
  const { properties, required } = api.components.schemas[name] ?? { properties: {}, required: [] };
  const accepts = (changes: object) => schema.safeParse({ ...valid, ...changes }).success;

  it("has the same fields", () => {
    expect(accepts({})).toBe(true);
    expect(Object.keys(valid).sort()).toEqual([...required].sort());
  });

  it.each(Object.entries(properties).filter(([, { maxLength }]) => maxLength))(
    "%s",
    (field, { minLength = 0, maxLength = 0 }) => {
      expect(accepts({ [field]: "x".repeat(maxLength) })).toBe(true);
      expect(accepts({ [field]: "x".repeat(maxLength + 1) })).toBe(false);
      expect(accepts({ [field]: "x".repeat(minLength) })).toBe(true);
      if (minLength > 0) expect(accepts({ [field]: "x".repeat(minLength - 1) })).toBe(false);
      // Python counts one emoji as one character, and JavaScript counts two.
      expect(accepts({ [field]: "🎵".repeat(maxLength) })).toBe(true);
    },
  );
});

describe("eventSchema", () => {
  const problems = (changes: object) =>
    Object.fromEntries(
      (eventSchema.safeParse({ ...event, ...changes }).error?.issues ?? []).map((issue) => [
        issue.path.join("."),
        issue.message,
      ]),
    );

  it("says what to do, in words", () => {
    expect(problems({ venue_id: "", title: " a ", category: "", starts_at_local: "" })).toEqual({
      venue_id: "Choose a venue",
      title: "Use at least 3 characters",
      category: "Choose a kind of event",
      starts_at_local: "Choose a date and time",
    });
  });

  it("wants sales to open before the event starts", () => {
    const message = "Sales must open before the event starts";
    expect(problems({ sales_open_at_local: "2027-02-14T19:30" })).toEqual({
      sales_open_at_local: message,
    });
  });
});

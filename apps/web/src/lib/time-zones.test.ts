import { afterEach, expect, it, vi } from "vitest";

import { ownTimeZone, timeZones } from "./time-zones";

afterEach(() => vi.restoreAllMocks());

const computerIn = (timeZone: string) =>
  vi
    .spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions")
    .mockReturnValue({ timeZone } as Intl.ResolvedDateTimeFormatOptions);

it("offers each place once, by the name that people use today", () => {
  const zones = timeZones();
  expect(zones).toContain("Asia/Kolkata");
  expect(zones).not.toContain("Asia/Calcutta");
  expect(new Set(zones).size).toBe(zones.length);
});

it("suggests the time zone of this computer", () => {
  computerIn("Asia/Calcutta");
  expect(ownTimeZone()).toBe("Asia/Kolkata");
});

it("suggests nothing when the computer does not know where it is", () => {
  computerIn("Etc/Unknown");
  expect(ownTimeZone()).toBeUndefined();
});

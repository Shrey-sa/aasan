type Parts = Partial<Record<Intl.DateTimeFormatPartTypes, string>>;

function partsOf(moment: Date, timeZone: string, options: Intl.DateTimeFormatOptions): Parts {
  const format = new Intl.DateTimeFormat("en-GB", { ...options, timeZone });
  return Object.fromEntries(format.formatToParts(moment).map(({ type, value }) => [type, value]));
}

/** Write a moment as the clock at a place shows it: "Sun 14 Feb, 7:30 pm". */
export function timeAt(moment: string, timeZone: string): string {
  const { weekday, day, month, hour, minute, dayPeriod } = partsOf(new Date(moment), timeZone, {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  });
  return `${weekday} ${day} ${month}, ${Number(hour) || 12}:${minute} ${dayPeriod?.toLowerCase()}`;
}

/**
 * Write a venue's local time, such as "2027-02-14T19:30:00", for people.
 *
 * It is already the right time for the venue. Reading and writing it as if it were UTC
 * keeps it unchanged, so that a server or browser in another country shows the same.
 */
export function venueTime(local: string): string {
  return timeAt(`${local}Z`, "UTC");
}

/** Only the time of day from a venue's local time: "7:30 pm". */
export function venueClock(local: string): string {
  return venueTime(local).split(", ")[1] ?? "";
}

// Each language knows the short names of the zones that its own readers use.
const LANGUAGES = ["en-IN", "en-GB", "en-US", "en-AU"];

/** The short name of a time zone at some moment, such as "IST", or "GMT+5:45" without one. */
export function zoneName(moment: string, timeZone: string): string {
  const names = LANGUAGES.map((language) => {
    const format = new Intl.DateTimeFormat(language, { timeZone, timeZoneName: "short" });
    return format.formatToParts(new Date(moment)).find(({ type }) => type === "timeZoneName")
      ?.value;
  }).filter((name) => name !== undefined);
  return names.find((name) => !/[+-]/.test(name)) ?? names[0] ?? timeZone;
}

/** A day of the calendar, such as "2027-02-14", in the forms that we show. */
export function calendarDay(date: string) {
  const moment = new Date(`${date}T00:00:00Z`);
  const short = partsOf(moment, "UTC", { weekday: "short", day: "numeric", month: "short" });
  const long = partsOf(moment, "UTC", { weekday: "long", month: "long", year: "numeric" });
  return {
    weekday: short.weekday ?? "",
    day: short.day ?? "",
    month: short.month ?? "",
    full: `${long.weekday} ${short.day} ${long.month} ${long.year}`,
  };
}

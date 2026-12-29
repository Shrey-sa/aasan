const format = new Intl.DateTimeFormat("en-GB", {
  weekday: "short",
  day: "numeric",
  month: "short",
  hour: "numeric",
  minute: "2-digit",
  hour12: true,
  timeZone: "UTC",
});

/**
 * Write a venue's local time, such as "2027-02-14T19:30:00", for people.
 *
 * It is already the right time for the venue. Reading and writing it as if it were UTC
 * keeps it unchanged, so that a server or browser in another country shows the same.
 */
export function venueTime(local: string): string {
  const parts = Object.fromEntries(
    format.formatToParts(new Date(`${local}Z`)).map(({ type, value }) => [type, value]),
  );
  const { weekday, day, month, hour, minute, dayPeriod } = parts;
  return `${weekday} ${day} ${month}, ${Number(hour) || 12}:${minute} ${dayPeriod?.toLowerCase()}`;
}

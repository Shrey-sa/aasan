// Browsers still offer the old names of these places.
const NEW_NAMES: Record<string, string> = {
  "Asia/Calcutta": "Asia/Kolkata",
  "Asia/Katmandu": "Asia/Kathmandu",
  "Asia/Rangoon": "Asia/Yangon",
  "Asia/Saigon": "Asia/Ho_Chi_Minh",
  "Europe/Kiev": "Europe/Kyiv",
};

const currentName = (zone: string) => NEW_NAMES[zone] ?? zone;

/** Every time zone that this browser knows, for a list to choose from. */
export function timeZones(): string[] {
  return [...new Set(Intl.supportedValuesOf("timeZone").map(currentName))].sort();
}

/** The time zone of this computer, if it is one that people can choose. */
export function ownTimeZone(): string | undefined {
  const own = currentName(Intl.DateTimeFormat().resolvedOptions().timeZone);
  return timeZones().includes(own) ? own : undefined;
}

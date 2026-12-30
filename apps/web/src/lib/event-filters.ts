import type { Category } from "@aasan/contracts";

import { isCategory } from "./categories";
import { pageNumber, type Typed } from "./paging";

/** What a customer is looking for. It lives in the web address, so a list can be shared. */
export interface EventFilters {
  city?: string | undefined;
  category?: Category | undefined;
  /** The day at the venue, such as "2027-02-14". */
  date?: string | undefined;
  page: number;
}

/** Read the filters, and leave out anything that nobody could have chosen on the page. */
export function filtersFrom({ city, category, date, page }: Typed): EventFilters {
  return {
    ...(isCity(city) && { city }),
    ...(isCategory(category) && { category }),
    ...(isDate(date) && { date }),
    page: pageNumber(page),
  };
}

/** Only the filters that are set, as the API and our own addresses expect them. */
export function chosenIn({ city, category, date }: Omit<EventFilters, "page">) {
  return { ...(city && { city }), ...(category && { category }), ...(date && { date }) };
}

/** The address of the same list with some changes. A new filter starts again at page 1. */
export function hrefFor(filters: EventFilters, changes: Partial<EventFilters> = {}): string {
  const isChanged = Object.keys(changes).length > 0;
  const page = changes.page ?? (isChanged ? 1 : filters.page);
  const query = new URLSearchParams(chosenIn({ ...filters, ...changes }));
  if (page > 1) query.set("page", String(page));
  return query.size > 0 ? `/?${query}` : "/";
}

function isCity(typed: unknown): typed is string {
  return typeof typed === "string" && /^[^\p{C}]{2,80}$/u.test(typed.trim());
}

function isDate(typed: unknown): typed is string {
  if (typeof typed !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(typed)) return false;
  // JavaScript turns 30 February into 2 March, so compare it with what was typed.
  const date = new Date(`${typed}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().startsWith(typed);
}

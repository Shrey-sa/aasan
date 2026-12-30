const LAST_PAGE = 10_000; // The API's own limit.

/** What Next.js passes to a page as its "searchParams". */
export type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export function pageNumber(typed: string | string[] | undefined): number {
  const page = Number(typed);
  const isUsable = typeof typed === "string" && Number.isInteger(page);
  return isUsable && page >= 1 && page <= LAST_PAGE ? page : 1;
}

export function pageCount({ total, page_size }: { total: number; page_size: number }): number {
  return Math.ceil(total / page_size);
}

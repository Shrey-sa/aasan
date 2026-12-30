import Link from "next/link";
import type { ReactNode } from "react";

interface Props {
  page: number;
  pageCount: number;
  /** Pages are ordinary links, so they can be shared and opened in a new tab. */
  hrefFor: (page: number) => string;
}

/** The first page, the last page and the pages around the current one. */
function pagesToShow(page: number, pageCount: number): number[] {
  const nearby = [1, page - 1, page, page + 1, pageCount];
  return [...new Set(nearby)].filter((n) => n >= 1 && n <= pageCount).sort((a, b) => a - b);
}

export function Pagination({ page, pageCount, hrefFor }: Props) {
  if (pageCount <= 1) return null;
  const pages = pagesToShow(page, pageCount);

  const link = (to: number, name: string, content: ReactNode) => (
    <Link
      href={hrefFor(to)}
      aria-label={name}
      aria-current={to === page ? "page" : undefined}
      className="grid min-h-11 min-w-11 place-items-center px-3 font-medium hover:bg-wash aria-[current=page]:bg-ink aria-[current=page]:text-paper aria-[current=page]:outline-ink"
    >
      {content}
    </Link>
  );

  return (
    <nav aria-label="Pages">
      <ul className="flex flex-wrap items-center gap-1">
        {page > 1 && <li>{link(page - 1, "Previous page", "Previous")}</li>}
        {pages.map((n, i) => (
          <li key={n} className="flex items-center gap-1">
            {n - (pages[i - 1] ?? n) > 1 && (
              <span aria-hidden className="px-1">
                …
              </span>
            )}
            {link(n, `Page ${n}`, n)}
          </li>
        ))}
        {page < pageCount && <li>{link(page + 1, "Next page", "Next")}</li>}
      </ul>
    </nav>
  );
}

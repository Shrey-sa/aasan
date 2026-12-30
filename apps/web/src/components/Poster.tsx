import type { Category } from "@aasan/contracts";
import clsx from "clsx";
import Link from "next/link";

import { LOOKS } from "./poster-looks";

interface Props {
  title: string;
  category: Category;
  when: string;
  where: string;
  /** Leave it out for a poster that leads nowhere. */
  href?: string;
}

export function Poster({ title, category, when, where, href }: Props) {
  const { colours, mark, pattern } = LOOKS[category];
  return (
    <article
      className={clsx(
        // Sizes follow the width of the poster itself (cqw), wherever it is placed.
        "group @container relative overflow-hidden",
        "focus-within:outline-3 focus-within:outline-offset-3 focus-within:outline-ink",
        colours,
      )}
    >
      <svg
        viewBox="0 0 300 400"
        preserveAspectRatio="xMidYMax slice"
        aria-hidden
        className={clsx("absolute inset-0 size-full", mark)}
      >
        {pattern}
      </svg>
      <div className="relative flex min-h-[calc(100cqw*4/3)] flex-col p-[7cqw]">
        <h3
          className={clsx(
            "font-display leading-[0.86] font-bold tracking-tight wrap-break-word",
            title.length > 40 ? "text-[10.5cqw]" : "text-[16.5cqw]",
          )}
        >
          {href ? (
            // The link covers the whole poster, but is read out as the title alone.
            <Link
              href={href}
              className="decoration-4 underline-offset-4 outline-none group-hover:underline after:absolute after:inset-[-100vmax]"
            >
              {title}
            </Link>
          ) : (
            title
          )}
        </h3>
        <p className="mt-auto pt-[4cqw] text-[clamp(0.8125rem,6.2cqw,1.25rem)] leading-snug font-medium">
          {when}
          <br />
          {where}
        </p>
      </div>
    </article>
  );
}

import type { Category } from "@aasan/contracts";
import clsx from "clsx";
import Link from "next/link";
import type { ReactNode } from "react";

const at = (count: number, draw: (i: number) => ReactNode) =>
  Array.from({ length: count }, (_, i) => draw(i));

// Events have no pictures yet, so the kind of event decides how its poster looks.
// A new category in the API is a type error here until it has a look.
const LOOKS: Record<Category, { colours: string; mark: string; pattern: ReactNode }> = {
  music: {
    colours: "bg-music text-ink",
    mark: "text-music-mark",
    // Seven strings, still moving.
    pattern: at(7, (i) => (
      <path
        key={i}
        d={`M0 ${235 + i * 9}C70 ${205 + i * 10} 110 ${268 + i * 6} 170 ${228 + i * 9}S260 ${222 + i * 8} 300 ${190 + i * 11}`}
        fill="none"
        stroke="currentColor"
        strokeWidth={1.2 + i * 0.35}
      />
    )),
  },
  comedy: {
    colours: "bg-comedy text-ink",
    mark: "text-comedy-mark",
    pattern: <path d="M75 185a75 75 0 0 0 150 0Z" fill="currentColor" />,
  },
  theatre: {
    colours: "bg-theatre text-paper",
    mark: "text-theatre-mark",
    // Curtains.
    pattern: (
      <g fill="currentColor">
        <path d="M0 170Q45 290 0 400ZM300 170Q255 290 300 400Z" />
        <path d="M0 170Q95 300 52 400H0ZM300 170Q205 300 248 400H300Z" opacity="0.55" />
      </g>
    ),
  },
  sports: {
    colours: "bg-sports text-ink",
    mark: "text-sports-mark",
    // The bend of a running track.
    pattern: at(5, (i) => (
      <circle
        key={i}
        cx="330"
        cy="330"
        r={70 + i * 32}
        fill="none"
        stroke="currentColor"
        strokeWidth="5"
      />
    )),
  },
  workshop: {
    colours: "bg-workshop text-paper",
    mark: "text-workshop-mark",
    // Clay on a wheel, from above.
    pattern: at(3, (i) => (
      <ellipse
        key={i}
        cx="190"
        cy="225"
        rx={24 + i * 30}
        ry={11 + i * 16}
        fill="none"
        stroke="currentColor"
        strokeWidth="9"
      />
    )),
  },
};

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

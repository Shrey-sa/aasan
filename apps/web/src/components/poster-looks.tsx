import type { Category } from "@aasan/contracts";
import type { ReactNode } from "react";

const at = (count: number, draw: (i: number) => ReactNode) =>
  Array.from({ length: count }, (_, i) => draw(i));

// Events have no pictures yet, so the kind of event decides how its poster looks.
// A new category in the API is a type error here until it has a look.
/** The drawings are made for a space of 300 by 400. */
export const LOOKS: Record<
  Category,
  { colours: string; mark: string; pattern: ReactNode; isStretched?: true }
> = {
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
    isStretched: true, // Curtains hang at both sides, however wide the stage is.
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

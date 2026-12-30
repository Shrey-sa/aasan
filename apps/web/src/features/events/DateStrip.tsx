"use client";

import clsx from "clsx";
import Link from "next/link";
import { Fragment, useEffect, useRef } from "react";

import { calendarDay } from "@/lib/time";

interface Day {
  date: string;
  count: number;
  href: string;
}

interface Props {
  /** Only days that have something on. */
  days: Day[];
  chosen?: string | undefined;
  allDaysHref: string;
}

const CELL =
  "block min-w-18 px-3 pt-3 pb-2.5 text-center text-base/tight whitespace-nowrap hover:bg-wash " +
  "aria-[current]:bg-ink aria-[current]:text-paper aria-[current]:-outline-offset-6";

export function DateStrip({ days, chosen, allDaysHref }: Props) {
  const strip = useRef<HTMLElement>(null);

  // Scrolls only the strip. scrollIntoView could also move the page.
  useEffect(() => {
    const nav = strip.current;
    const cell = nav?.querySelector<HTMLElement>("[aria-current=date]");
    if (nav && cell) nav.scrollLeft = cell.offsetLeft - (nav.clientWidth - cell.clientWidth) / 2;
  }, [chosen]);

  return (
    <nav
      ref={strip}
      aria-label="Days with events"
      className="relative overflow-x-auto border-b-6 border-ink"
    >
      <ul className="flex items-stretch">
        <li className="flex">
          <Link
            href={allDaysHref}
            scroll={false}
            aria-current={chosen ? undefined : "true"}
            className={clsx(CELL, "grid place-items-center font-medium")}
          >
            Any day
          </Link>
        </li>
        {days.map(({ date, count, href }, i) => {
          const { weekday, day, month, full } = calendarDay(date);
          const isNewMonth = days[i - 1]?.date.slice(0, 7) !== date.slice(0, 7);
          return (
            <Fragment key={date}>
              {isNewMonth && (
                <li
                  aria-hidden
                  className="grid place-items-center pr-1 pl-5 font-display text-2xl/none font-bold"
                >
                  {month}
                </li>
              )}
              <li>
                <Link
                  href={href}
                  scroll={false}
                  aria-current={date === chosen ? "date" : undefined}
                  className={CELL}
                >
                  <span className="sr-only">
                    {full}, {count} {count === 1 ? "event" : "events"}
                  </span>
                  <span aria-hidden>
                    {weekday}
                    <span className="block pt-1 font-display text-4xl/none font-bold">{day}</span>
                    {count} on
                  </span>
                </Link>
              </li>
            </Fragment>
          );
        })}
      </ul>
    </nav>
  );
}

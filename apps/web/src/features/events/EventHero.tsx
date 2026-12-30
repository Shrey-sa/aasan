import type { EventSummary } from "@aasan/contracts";
import clsx from "clsx";

import { LOOKS } from "@/components/poster-looks";
import { Strings } from "@/components/Strings";
import { calendarDay, timeAt, venueClock, zoneName } from "@/lib/time";

/** Longer titles need smaller letters. The sizes follow the width of the poster (cqw). */
function titleSize(title: string): string {
  if (title.length <= 30) return "text-[24cqw] @3xl:text-[min(18cqw,17rem)]";
  if (title.length <= 60) return "text-[16cqw] @3xl:text-[min(11cqw,10.5rem)]";
  return "text-[11.5cqw] @3xl:text-[min(7cqw,6.5rem)]";
}

interface Props {
  event: EventSummary;
  now: Date;
}

/** The top of an event's own page: its poster, as wide as the screen. */
export function EventHero({ event, now }: Props) {
  const { title, category, venue, starts_at, starts_at_local, sales_open_at } = event;
  const { colours, mark, pattern, isStretched } = LOOKS[category];
  const saleTime = `${timeAt(sales_open_at, venue.timezone)} ${zoneName(sales_open_at, venue.timezone)}`;

  return (
    <header className={clsx("@container relative overflow-hidden", colours)}>
      {category === "music" ? (
        <Strings className={clsx("absolute inset-x-0 top-0 h-3/5 w-full @3xl:h-full", mark)} />
      ) : (
        <svg
          viewBox="0 0 300 400"
          aria-hidden
          preserveAspectRatio={isStretched ? "none" : "xMaxYMax meet"}
          className={clsx("absolute inset-0 size-full @max-3xl:opacity-70", mark)}
        >
          {pattern}
        </svg>
      )}
      <div className="pointer-events-none relative mx-auto flex max-w-7xl flex-col gap-10 px-5 pt-8 sm:px-8 @3xl:min-h-168">
        <h1
          className={clsx(
            "font-display leading-[0.8] font-bold tracking-tight text-balance wrap-break-word",
            titleSize(title),
          )}
        >
          {title}
        </h1>
        <div className="pointer-events-auto mt-auto grid items-end gap-x-10 gap-y-6 @3xl:grid-cols-[1fr_1fr_auto] @3xl:pt-24">
          <p className="@3xl:pb-8">
            <time dateTime={starts_at}>
              <span className="block font-medium">
                {calendarDay(starts_at_local.slice(0, 10)).full}
              </span>
              <span className="block font-display text-5xl/none font-semibold">
                {venueClock(starts_at_local)} {zoneName(starts_at, venue.timezone)}
              </span>
            </time>
          </p>
          <p className="@3xl:pb-8">
            <span className="block font-medium">{venue.city}</span>
            <span className="block font-display text-5xl/none font-semibold">{venue.name}</span>
          </p>
          <p className="-mx-5 bg-ink p-5 font-medium text-paper sm:-mx-8 sm:px-8 @3xl:mx-0 @3xl:max-w-80 @3xl:py-8">
            {new Date(starts_at) <= now
              ? "This event is over."
              : new Date(sales_open_at) <= now
                ? `Tickets went on sale on ${saleTime}`
                : `Tickets go on sale on ${saleTime}`}
          </p>
        </div>
      </div>
    </header>
  );
}

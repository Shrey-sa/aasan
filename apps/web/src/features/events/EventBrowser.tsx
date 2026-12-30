import { read } from "@/lib/api";
import { chosenIn, type EventFilters, hrefFor } from "@/lib/event-filters";
import { serverApi } from "@/lib/session";

import { DateStrip } from "./DateStrip";
import { EventFilterForm } from "./EventFilterForm";

/** The controls above the list. They offer only cities and days that have something on. */
export async function EventBrowser({ filters }: { filters: EventFilters }) {
  const api = await serverApi();
  const [cities, days] = await Promise.all([
    read(api.GET("/api/v1/events/cities")),
    read(api.GET("/api/v1/events/days", { params: { query: chosenIn(filters) } })),
  ]);

  return (
    <>
      <EventFilterForm cities={cities} filters={filters} />
      {days.length > 0 && (
        <DateStrip
          chosen={filters.date}
          allDaysHref={hrefFor(filters, { date: undefined })}
          days={days.map((day) => ({ ...day, href: hrefFor(filters, { date: day.date }) }))}
        />
      )}
    </>
  );
}

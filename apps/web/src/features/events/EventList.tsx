import { ButtonLink } from "@/components/Button";
import { EmptyState } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import { read } from "@/lib/api";
import { chosenIn, type EventFilters, hrefFor } from "@/lib/event-filters";
import { pageCount } from "@/lib/paging";
import { serverApi } from "@/lib/session";
import { calendarDay } from "@/lib/time";

import { EventGrid } from "./EventGrid";

export async function EventList({ filters }: { filters: EventFilters }) {
  const query = { ...chosenIn(filters), page: filters.page };
  const found = await read((await serverApi()).GET("/api/v1/events", { params: { query } }));

  if (found.total === 0) {
    return Object.keys(chosenIn(filters)).length > 0 ? (
      <EmptyState title="Nothing matches" action={<ButtonLink href="/">Clear filters</ButtonLink>}>
        Try another day, another city or another kind of event.
      </EmptyState>
    ) : (
      <EmptyState title="Nothing is on yet">
        Events appear here as soon as an organiser publishes one.
      </EmptyState>
    );
  }

  if (found.items.length === 0) {
    const firstPage = hrefFor(filters, { page: 1 });
    return (
      <EmptyState
        title="There are not that many pages"
        action={<ButtonLink href={firstPage}>Go to the first page</ButtonLink>}
      >
        Some events may have started since you last looked.
      </EmptyState>
    );
  }

  return (
    <div className="grid gap-8">
      <h2 className="text-xl font-medium">{describe(found.total, filters)}</h2>
      <EventGrid events={found.items} />
      <Pagination
        page={filters.page}
        pageCount={pageCount(found)}
        hrefFor={(page) => hrefFor(filters, { page })}
      />
    </div>
  );
}

function describe(total: number, { city, date }: EventFilters): string {
  const events = total === 1 ? "1 event" : `${total} events`;
  return [events, city && `in ${city}`, date && `on ${calendarDay(date).full}`]
    .filter(Boolean)
    .join(" ");
}

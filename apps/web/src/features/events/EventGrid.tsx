import type { EventSummary } from "@aasan/contracts";

import { Skeleton } from "@/components/Feedback";
import { Poster } from "@/components/Poster";
import { venueTime } from "@/lib/time";

const GRID = "grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4";

export function EventGrid({ events }: { events: EventSummary[] }) {
  return (
    <ul className={GRID}>
      {events.map((event) => (
        <li key={event.id}>
          <Poster
            href={`/events/${event.id}`}
            title={event.title}
            category={event.category}
            when={venueTime(event.starts_at_local)}
            where={`${event.venue.name}, ${event.venue.city}`}
          />
        </li>
      ))}
    </ul>
  );
}

export function EventGridSkeleton({ count }: { count: number }) {
  return (
    <div className={GRID}>
      {Array.from({ length: count }, (_, i) => (
        <Skeleton key={i} className="aspect-3/4" />
      ))}
    </div>
  );
}

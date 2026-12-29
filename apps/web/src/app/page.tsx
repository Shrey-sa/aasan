import { EmptyState } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { Poster } from "@/components/Poster";
import { read } from "@/lib/api";
import { serverApi } from "@/lib/session";
import { venueTime } from "@/lib/time";

export default async function HomePage() {
  const { items } = await read((await serverApi()).GET("/api/v1/events"));

  return (
    <>
      <PageHeader title="What’s on" />
      {items.length === 0 ? (
        <EmptyState title="Nothing is on yet">
          Events appear here as soon as an organiser publishes one.
        </EmptyState>
      ) : (
        <ul className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
          {items.map((event) => (
            <li key={event.id}>
              <Poster
                title={event.title}
                category={event.category}
                when={venueTime(event.starts_at_local)}
                where={`${event.venue.name}, ${event.venue.city}`}
              />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

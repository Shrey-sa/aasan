import type { EventSummary } from "@aasan/contracts";

import { read } from "@/lib/api";
import { serverApi } from "@/lib/session";

import { EventGrid } from "./EventGrid";

export const NEARBY_COUNT = 4;

/** What else is on in the same city. */
export async function NearbyEvents({ event }: { event: EventSummary }) {
  const { city } = event.venue;
  const query = { city, page_size: NEARBY_COUNT + 1 }; // One more, because it may find itself.
  const { items } = await read((await serverApi()).GET("/api/v1/events", { params: { query } }));
  const others = items.filter(({ id }) => id !== event.id).slice(0, NEARBY_COUNT);
  if (others.length === 0) return null;

  return (
    <section className="grid gap-6">
      <h2 className="font-display text-4xl/none font-semibold">Also in {city}</h2>
      <EventGrid events={others} />
    </section>
  );
}

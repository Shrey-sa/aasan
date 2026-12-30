import type { EventDetail } from "@aasan/contracts";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache, Suspense } from "react";

import { Column } from "@/components/Column";
import { Loading } from "@/components/Feedback";
import { EventGridSkeleton } from "@/features/events/EventGrid";
import { EventHero } from "@/features/events/EventHero";
import { NEARBY_COUNT, NearbyEvents } from "@/features/events/NearbyEvents";
import { OptionalBoundary } from "@/features/events/SectionBoundary";
import { ApiError, read } from "@/lib/api";
import { serverApi } from "@/lib/session";
import { venueTime } from "@/lib/time";

interface Props {
  params: Promise<{ id: string }>;
}

/** The title and the page both need the event, but the API is asked only once. */
const getEvent = cache(async (id: string): Promise<EventDetail> => {
  try {
    const api = await serverApi();
    return await read(api.GET("/api/v1/events/{event_id}", { params: { path: { event_id: id } } }));
  } catch (error) {
    // 422 means that the address does not even contain an ID.
    if (error instanceof ApiError && [404, 422].includes(error.status)) notFound();
    throw error;
  }
});

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { title, venue, starts_at_local } = await getEvent((await params).id);
  const description = `${venueTime(starts_at_local)} at ${venue.name}, ${venue.city}`;
  return { title, description, openGraph: { title, description } };
}

export default async function EventPage({ params }: Props) {
  const event = await getEvent((await params).id);

  return (
    <article>
      <EventHero event={event} now={new Date()} />
      <Column>
        <div className="grid gap-16 pt-6">
          <section className="grid gap-4">
            <h2 className="font-display text-4xl/none font-semibold">About the event</h2>
            {/* React writes it as text, so tags that an organiser types are only shown. */}
            <p className="max-w-prose wrap-break-word whitespace-pre-line">{event.description}</p>
          </section>
          {/* The event itself never waits for this. It arrives a moment later. */}
          <OptionalBoundary>
            <Suspense
              fallback={
                <Loading label="Loading other events">
                  <EventGridSkeleton count={NEARBY_COUNT} />
                </Loading>
              }
            >
              <NearbyEvents event={event} />
            </Suspense>
          </OptionalBoundary>
        </div>
      </Column>
    </article>
  );
}

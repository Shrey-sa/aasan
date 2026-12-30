import type { Metadata } from "next";

import { PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { EditEvent } from "@/features/events/EditEvent";
import { EventActions } from "@/features/events/EventActions";
import { read } from "@/lib/api";
import { orNotFound, requireUser, serverApi } from "@/lib/session";
import { venueTime } from "@/lib/time";

export const metadata: Metadata = { title: "Your event" };

export default async function OwnEventPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  await requireUser(`/organiser/events/${id}`, "organiser");

  const api = await serverApi();
  const path = { event_id: id };
  const [event, venues] = await Promise.all([
    orNotFound(read(api.GET("/api/v1/organiser/events/{event_id}", { params: { path } }))),
    read(api.GET("/api/v1/organiser/venues")),
  ]);
  const { title, status, venue } = event;

  return (
    <>
      <PageHeader
        title={title}
        description={`${venueTime(event.starts_at_local)} at ${venue.name}, ${venue.city}`}
        actions={<EventActions id={id} title={title} status={status} />}
      />
      <p className="mb-10">
        <StatusBadge status={status} />
      </p>
      {status === "cancelled" ? (
        <p>This event was cancelled, so it can no longer change.</p>
      ) : (
        <EditEvent event={event} venues={venues} />
      )}
    </>
  );
}

"use client";

import type { OwnEvent, Venue } from "@aasan/contracts";
import { useRouter } from "next/navigation";

import { read } from "@/lib/api";
import { useApi } from "@/lib/current-user";

import type { CheckedEvent } from "./event-schema";
import { EventForm } from "./EventForm";

export function EditEvent({ event, venues }: { event: OwnEvent; venues: Venue[] }) {
  const api = useApi();
  const router = useRouter();
  const { id, title, description, category, venue, starts_at_local, sales_open_at_local } = event;
  const isPublished = event.status === "published";

  async function save(changed: CheckedEvent) {
    await read(
      api.PATCH("/api/v1/organiser/events/{event_id}", {
        params: { path: { event_id: id } },
        body: isPublished ? { title: changed.title, description: changed.description } : changed,
      }),
    );
    router.refresh();
  }

  return (
    <EventForm
      form={id}
      venues={venues}
      initial={{
        title,
        description,
        category,
        venue_id: venue.id,
        starts_at_local,
        sales_open_at_local,
      }}
      isPublished={isPublished}
      submitLabel="Save changes"
      doneMessage="Saved"
      onSubmit={save}
    />
  );
}

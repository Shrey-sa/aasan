"use client";

import type { Venue } from "@aasan/contracts";
import { useRouter } from "next/navigation";

import { read } from "@/lib/api";
import { useApi } from "@/lib/current-user";

import type { CheckedEvent } from "./event-schema";
import { EventForm } from "./EventForm";

export function NewEvent({ venues }: { venues: Venue[] }) {
  const api = useApi();
  const router = useRouter();

  async function create(event: CheckedEvent) {
    const { id } = await read(api.POST("/api/v1/organiser/events", { body: event }));
    router.push(`/organiser/events/${id}`);
  }

  return <EventForm form="new-event" venues={venues} submitLabel="Save draft" onSubmit={create} />;
}

import type { Metadata } from "next";

import { ButtonLink } from "@/components/Button";
import { EmptyState } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { NewEvent } from "@/features/events/NewEvent";
import { read } from "@/lib/api";
import { requireUser, serverApi } from "@/lib/session";

export const metadata: Metadata = { title: "New event" };

export default async function NewEventPage() {
  await requireUser("/organiser/events/new", "organiser");
  const venues = await read((await serverApi()).GET("/api/v1/organiser/venues"));

  return (
    <>
      <PageHeader title="New event" description="Only you can see it until you publish it." />
      {venues.length === 0 ? (
        <EmptyState
          title="Add a venue first"
          action={<ButtonLink href="/organiser/venues">Add a venue</ButtonLink>}
        >
          An event needs a place, which also decides its time zone.
        </EmptyState>
      ) : (
        <NewEvent venues={venues} />
      )}
    </>
  );
}

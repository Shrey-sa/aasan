import type { Metadata } from "next";

import { EmptyState } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { Table } from "@/components/Table";
import { AddVenue } from "@/features/venues/AddVenue";
import { read } from "@/lib/api";
import { requireUser, serverApi } from "@/lib/session";

export const metadata: Metadata = { title: "Your venues" };

export default async function VenuesPage() {
  await requireUser("/organiser/venues", "organiser");
  const venues = await read((await serverApi()).GET("/api/v1/organiser/venues"));

  return (
    <>
      <PageHeader title="Your venues" description="The places where your events happen." />
      <div className="grid gap-14">
        {venues.length === 0 ? (
          <EmptyState title="You have no venues yet">
            Add the first one below. Then you can create an event there.
          </EmptyState>
        ) : (
          <Table
            caption="Your venues"
            rows={venues}
            rowKey={(venue) => venue.id}
            columns={[
              { header: "Name", cell: (venue) => venue.name },
              { header: "City", cell: (venue) => venue.city },
              { header: "Time zone", cell: (venue) => venue.timezone.replaceAll("_", " ") },
            ]}
          />
        )}
        <section className="grid gap-6">
          <h2 className="font-display text-4xl/none font-semibold">Add a venue</h2>
          <AddVenue />
        </section>
      </div>
    </>
  );
}

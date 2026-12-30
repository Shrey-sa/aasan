import type { Metadata } from "next";
import Link from "next/link";

import { ButtonLink } from "@/components/Button";
import { EmptyState } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { Pagination } from "@/components/Pagination";
import { StatusBadge } from "@/components/StatusBadge";
import { Table } from "@/components/Table";
import { read } from "@/lib/api";
import { pageCount, pageNumber, type SearchParams } from "@/lib/paging";
import { requireUser, serverApi } from "@/lib/session";
import { venueTime } from "@/lib/time";

export const metadata: Metadata = { title: "Your events" };

export default async function OrganiserEventsPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const page = pageNumber((await searchParams).page);
  await requireUser(`/organiser/events?page=${page}`, "organiser");
  const events = await read(
    (await serverApi()).GET("/api/v1/organiser/events", { params: { query: { page } } }),
  );

  return (
    <>
      <PageHeader
        title="Your events"
        description="Drafts are visible only to you."
        actions={
          <div className="flex flex-wrap gap-3">
            <ButtonLink href="/organiser/events/new">New event</ButtonLink>
            <ButtonLink variant="secondary" href="/organiser/venues">
              Your venues
            </ButtonLink>
          </div>
        }
      />
      {events.total === 0 ? (
        <EmptyState title="You have no events yet">
          Add a venue first, then create your first event.
        </EmptyState>
      ) : (
        <div className="grid gap-8">
          <Table
            caption="Your events"
            rows={events.items}
            rowKey={(event) => event.id}
            columns={[
              {
                header: "Event",
                cell: (event) => (
                  <Link
                    href={`/organiser/events/${event.id}`}
                    className="font-bold underline underline-offset-4"
                  >
                    {event.title}
                  </Link>
                ),
              },
              { header: "Starts", cell: (event) => venueTime(event.starts_at_local) },
              { header: "Venue", cell: ({ venue }) => `${venue.name}, ${venue.city}` },
              { header: "Status", cell: (event) => <StatusBadge status={event.status} /> },
            ]}
          />
          <Pagination
            page={page}
            pageCount={pageCount(events)}
            hrefFor={(n) => `/organiser/events?page=${n}`}
          />
        </div>
      )}
    </>
  );
}

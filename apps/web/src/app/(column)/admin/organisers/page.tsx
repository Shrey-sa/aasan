import type { Metadata } from "next";

import { EmptyState } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { Pagination } from "@/components/Pagination";
import { Table } from "@/components/Table";
import { read } from "@/lib/api";
import { pageCount, pageNumber, type SearchParams } from "@/lib/paging";
import { requireUser, serverApi } from "@/lib/session";

export const metadata: Metadata = { title: "Applications" };

export default async function ApplicationsPage({ searchParams }: { searchParams: SearchParams }) {
  const page = pageNumber((await searchParams).page);
  await requireUser(`/admin/organisers?page=${page}`, "admin");
  const applications = await read(
    (await serverApi()).GET("/api/v1/admin/organisers", { params: { query: { page } } }),
  );

  return (
    <>
      <PageHeader
        title="Applications"
        description="People who want to publish events, oldest first."
      />
      {applications.total === 0 ? (
        <EmptyState title="Nobody is waiting">New applications appear here.</EmptyState>
      ) : (
        <div className="grid gap-8">
          <Table
            caption="Applications"
            rows={applications.items}
            rowKey={(organiser) => organiser.id}
            columns={[
              { header: "Organiser", cell: (organiser) => organiser.name },
              { header: "Applicant", cell: ({ applicant }) => applicant.display_name },
              { header: "Email", cell: ({ applicant }) => applicant.email },
            ]}
          />
          <Pagination
            page={page}
            pageCount={pageCount(applications)}
            hrefFor={(n) => `/admin/organisers?page=${n}`}
          />
        </div>
      )}
    </>
  );
}

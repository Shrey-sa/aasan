import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { EmptyState } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { Pagination } from "@/components/Pagination";
import { ReviewTable } from "@/features/organisers/ReviewTable";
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

  // After deciding on the last one of a page, that page no longer exists.
  if (page > 1 && applications.items.length === 0) redirect("/admin/organisers");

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
          <ReviewTable applications={applications.items} />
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

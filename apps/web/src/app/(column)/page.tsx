import { PageHeader } from "@/components/PageHeader";
import { EventBrowser } from "@/features/events/EventBrowser";
import { EventList } from "@/features/events/EventList";
import { FiltersBoundary, SectionBoundary } from "@/features/events/SectionBoundary";
import { filtersFrom, hrefFor } from "@/lib/event-filters";
import type { SearchParams } from "@/lib/paging";

export default async function HomePage({ searchParams }: { searchParams: SearchParams }) {
  const filters = filtersFrom(await searchParams);
  // A different list starts without the old one's error.
  const list = hrefFor(filters);

  // No loading screen here: the list is why people come, so it is in the first HTML,
  // also for search engines and for browsers without JavaScript.
  return (
    <>
      <PageHeader title="What’s on" />
      <FiltersBoundary>
        <EventBrowser filters={filters} />
      </FiltersBoundary>
      <div className="pt-8">
        <SectionBoundary key={list} title="The events could not be loaded">
          <EventList filters={filters} />
        </SectionBoundary>
      </div>
    </>
  );
}

"use client";

import dynamic from "next/dynamic";

import { Loading, Skeleton } from "@/components/Feedback";

/**
 * The server does not know the visitor's time zone, and knows other names for some zones.
 * So this form is not drawn there, and its code is loaded only when somebody opens the page.
 */
export const AddVenue = dynamic(() => import("./VenueForm").then((m) => m.VenueForm), {
  ssr: false,
  loading: () => (
    <Loading label="Loading the form">
      <Skeleton className="h-96 max-w-prose" />
    </Loading>
  ),
});

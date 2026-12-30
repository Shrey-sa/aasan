"use client";

import { catchError, type ErrorInfo } from "next/error";

import { ErrorState } from "@/components/Feedback";
import { requestIdOf } from "@/lib/api";

/** Keeps a problem inside one part of a page, so that the rest stays usable. */
export const SectionBoundary = catchError(({ title }: { title: string }, { error, retry }) => (
  <ErrorState title={title} requestId={requestIdOf(error)} onRetry={retry}>
    The problem is on our side. Please try again in a moment.
  </ErrorState>
));

/** For the controls above a list. A large message here would hide the list. */
export const FiltersBoundary = catchError((...[, { retry }]: [object, ErrorInfo]) => (
  <p className="pb-4">
    The filters could not be loaded.{" "}
    <button type="button" onClick={retry} className="font-bold underline underline-offset-4">
      Try again
    </button>
  </p>
));

/** For parts that nobody misses: they simply stay away. */
export const OptionalBoundary = catchError(() => null);

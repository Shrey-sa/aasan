"use client";

import { Column } from "@/components/Column";
import { ErrorState } from "@/components/Feedback";
import { requestIdOf } from "@/lib/api";

interface Props {
  error: unknown;
  retry: () => void;
}

/** Shown when a page cannot be made. The header above it keeps working. */
export default function PageError({ error, retry }: Props) {
  return (
    <Column>
      <ErrorState
        isWholePage
        title="This page could not be loaded"
        requestId={requestIdOf(error)}
        onRetry={retry}
      >
        The problem is on our side. Please try again in a moment.
      </ErrorState>
    </Column>
  );
}

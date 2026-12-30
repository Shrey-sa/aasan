"use client";

import { ErrorState } from "@/components/Feedback";

interface Props {
  error: unknown;
  retry: () => void;
}

/** Shown when a page cannot be made. The header above it keeps working. */
export default function PageError({ error, retry }: Props) {
  const digest = (error as { digest?: unknown } | null)?.digest;
  return (
    <ErrorState
      title="This page could not be loaded"
      requestId={typeof digest === "string" ? digest : undefined}
      onRetry={retry}
    >
      The problem is on our side. Please try again in a moment.
    </ErrorState>
  );
}

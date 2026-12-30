import type { Metadata } from "next";

import { ButtonLink } from "@/components/Button";
import { Column } from "@/components/Column";
import { EmptyState } from "@/components/Feedback";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <Column>
      <EmptyState
        isWholePage
        title="This page does not exist"
        action={<ButtonLink href="/">See what’s on</ButtonLink>}
      >
        The link may be old, or the address may have a typing mistake.
      </EmptyState>
    </Column>
  );
}

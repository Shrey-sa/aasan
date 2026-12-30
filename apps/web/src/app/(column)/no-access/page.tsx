import type { Metadata } from "next";

import { ButtonLink } from "@/components/Button";
import { EmptyState } from "@/components/Feedback";

export const metadata: Metadata = { title: "No access" };

export default function NoAccessPage() {
  return (
    <EmptyState
      isWholePage
      title="Your account cannot open that page"
      action={<ButtonLink href="/account">See your account</ButtonLink>}
    >
      If you were approved a moment ago, sign out and sign in again.
    </EmptyState>
  );
}

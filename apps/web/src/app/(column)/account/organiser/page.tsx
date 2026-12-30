import type { Metadata } from "next";

import { ButtonLink } from "@/components/Button";
import { EmptyState } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { ApplicationForm } from "@/features/organisers/ApplicationForm";
import { requireUser } from "@/lib/session";

export const metadata: Metadata = { title: "Become an organiser" };

export default async function OrganiserApplicationPage() {
  const { organiser } = await requireUser("/account/organiser");

  return (
    <>
      <PageHeader
        title="Become an organiser"
        description="Tell us who you are. One of our admins reads every application."
      />
      {organiser?.status === "pending" && (
        <EmptyState title="We have your application">
          {`${organiser.name} is waiting for review. Once it is approved, you are signed out, and
          sign in again with a one-time code from your phone.`}
        </EmptyState>
      )}
      {organiser?.status === "approved" && (
        <EmptyState
          title={`${organiser.name} is approved`}
          action={<ButtonLink href="/organiser/events">See your events</ButtonLink>}
        >
          You can add venues and publish events.
        </EmptyState>
      )}
      {(!organiser || organiser.status === "rejected") && (
        <div className="grid gap-10">
          {organiser && (
            <EmptyState title={`${organiser.name} was not approved`}>
              {`The reason: ${organiser.decision_reason}. You can change it and apply again.`}
            </EmptyState>
          )}
          <ApplicationForm name={organiser?.name} />
        </div>
      )}
    </>
  );
}

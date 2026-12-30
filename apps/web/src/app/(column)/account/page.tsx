import type { Metadata } from "next";

import { ButtonLink } from "@/components/Button";
import { PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { SignOutButton } from "@/features/account/SignOutButton";
import { requireUser } from "@/lib/session";

export const metadata: Metadata = { title: "Your account" };

export default async function AccountPage() {
  const user = await requireUser("/account");

  return (
    <>
      <PageHeader title={user.display_name} description={user.email} />
      <section className="mb-12 grid justify-items-start gap-3">
        <h2 className="font-display text-4xl/none font-semibold">Organising events</h2>
        {user.organiser ? (
          <>
            <p className="flex flex-wrap gap-x-4">
              {user.organiser.name} <StatusBadge status={user.organiser.status} />
            </p>
            <ButtonLink variant="secondary" href="/account/organiser">
              See your application
            </ButtonLink>
          </>
        ) : (
          <>
            <p>Do you want to sell tickets for your own events?</p>
            <ButtonLink variant="secondary" href="/account/organiser">
              Become an organiser
            </ButtonLink>
          </>
        )}
      </section>
      <div className="flex flex-wrap gap-3">
        <SignOutButton />
        <SignOutButton everywhere />
      </div>
    </>
  );
}

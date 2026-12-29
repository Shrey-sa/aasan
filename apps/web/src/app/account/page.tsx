import type { Metadata } from "next";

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
      {user.organiser && (
        <section className="mb-10 grid gap-1">
          <h2 className="font-display text-3xl font-semibold">{user.organiser.name}</h2>
          <p>
            <StatusBadge status={user.organiser.status} />
          </p>
          {user.organiser.decision_reason && <p>{user.organiser.decision_reason}</p>}
        </section>
      )}
      <div className="flex flex-wrap gap-3">
        <SignOutButton />
        <SignOutButton everywhere />
      </div>
    </>
  );
}

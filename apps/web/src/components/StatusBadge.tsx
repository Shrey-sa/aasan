import type { EventStatus, OrganiserStatus } from "@aasan/contracts";
import clsx from "clsx";

type Status = EventStatus | OrganiserStatus;

// A new status in the API is a type error here until it has a name and a look.
const LOOKS: Record<Status, { name: string; dot: string }> = {
  draft: { name: "Draft", dot: "border-2 border-ink-soft" },
  published: { name: "Published", dot: "bg-theatre" },
  cancelled: { name: "Cancelled", dot: "bg-danger" },
  pending: { name: "Waiting for review", dot: "border-2 border-ink-soft" },
  approved: { name: "Approved", dot: "bg-theatre" },
  rejected: { name: "Not approved", dot: "bg-danger" },
};

export function StatusBadge({ status }: { status: Status }) {
  const { name, dot } = LOOKS[status];
  return (
    <span className="inline-flex items-center gap-2 font-medium whitespace-nowrap">
      <span aria-hidden className={clsx("size-3 rounded-full", dot)} />
      {name}
    </span>
  );
}

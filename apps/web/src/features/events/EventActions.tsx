"use client";

import type { OwnEvent } from "@aasan/contracts";

import { ButtonLink } from "@/components/Button";
import { ConfirmAction } from "@/features/forms/ConfirmAction";
import { read } from "@/lib/api";
import { useApi } from "@/lib/current-user";

/** What an organiser can do with an event, besides changing its details. */
export function EventActions({ id, title, status }: Pick<OwnEvent, "id" | "title" | "status">) {
  const api = useApi();
  const event = { params: { path: { event_id: id } } };
  if (status === "cancelled") return null;

  return (
    <div className="flex flex-wrap gap-3">
      {status === "draft" ? (
        <ConfirmAction
          label="Publish"
          title={`Publish “${title}”?`}
          confirmLabel="Publish event"
          closeLabel="Keep as draft"
          action={() => read(api.POST("/api/v1/organiser/events/{event_id}/publish", event))}
        >
          <p>
            Everybody will see it. After that, the venue, times and kind of event can no longer
            change. You can still change the title and description.
          </p>
        </ConfirmAction>
      ) : (
        <ButtonLink variant="secondary" href={`/events/${id}`}>
          See its page
        </ButtonLink>
      )}
      <ConfirmAction
        label="Cancel event"
        variant="danger"
        title={`Cancel “${title}”?`}
        confirmLabel="Cancel this event"
        closeLabel="Go back"
        action={() => read(api.POST("/api/v1/organiser/events/{event_id}/cancel", event))}
      >
        <p>Nobody will see it any more. This cannot be undone.</p>
      </ConfirmAction>
    </div>
  );
}

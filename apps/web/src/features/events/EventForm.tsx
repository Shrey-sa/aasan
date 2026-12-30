"use client";

import type { Venue } from "@aasan/contracts";

import { DateTimeField, SelectField, TextAreaField, TextField } from "@/components/Fields";
import { ApiForm } from "@/features/forms/ApiForm";
import { CATEGORY_NAMES } from "@/lib/categories";

import { type CheckedEvent, eventSchema, type EventValues } from "./event-schema";

const NOTHING: EventValues = {
  title: "",
  description: "",
  category: "",
  venue_id: "",
  starts_at_local: "",
  sales_open_at_local: "",
};

const CATEGORIES = Object.entries(CATEGORY_NAMES).map(([value, label]) => ({ value, label }));

interface Props {
  /** "new-event", or the ID of the event. */
  form: string;
  venues: Pick<Venue, "id" | "name" | "city">[];
  initial?: EventValues;
  /** People may have bought tickets by now, so only the texts can change. */
  isPublished?: boolean;
  submitLabel: string;
  doneMessage?: string;
  onSubmit: (event: CheckedEvent) => Promise<void>;
}

/** Creates and changes events. */
export function EventForm({ venues, initial = NOTHING, isPublished = false, ...form }: Props) {
  return (
    <ApiForm {...form} schema={eventSchema} initial={initial}>
      {(field) => (
        <>
          <TextField label="Title" {...field("title")} />
          <TextAreaField
            label="Description"
            hint="Who performs, how long it lasts, and what people should bring."
            {...field("description")}
          />
          {!isPublished && (
            <>
              <SelectField
                label="Kind of event"
                placeholder="Choose one"
                options={CATEGORIES}
                {...field("category")}
              />
              <SelectField
                label="Venue"
                placeholder="Choose one"
                options={venues.map(({ id, name, city }) => ({
                  value: id,
                  label: `${name}, ${city}`,
                }))}
                {...field("venue_id")}
              />
              <DateTimeField
                label="Starts"
                hint="The time on the clock at the venue."
                {...field("starts_at_local")}
              />
              <DateTimeField
                label="Sales open"
                hint="Also the time at the venue."
                {...field("sales_open_at_local")}
              />
            </>
          )}
        </>
      )}
    </ApiForm>
  );
}

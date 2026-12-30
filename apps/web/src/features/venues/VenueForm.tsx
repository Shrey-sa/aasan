"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { SelectField, TextField } from "@/components/Fields";
import { ApiForm } from "@/features/forms/ApiForm";
import { read } from "@/lib/api";
import { useApi } from "@/lib/current-user";
import { ownTimeZone, timeZones } from "@/lib/time-zones";

import { venueSchema } from "./venue-schema";

/** Works only in the browser: see AddVenue. */
export function VenueForm() {
  const api = useApi();
  const router = useRouter();
  const [added, setAdded] = useState<string[]>([]);

  return (
    <div className="grid gap-6">
      <p role="status" className="font-medium empty:hidden">
        {added.length > 0 && `Added ${added.at(-1)}`}
      </p>
      <ApiForm
        key={added.length} // Starts again with empty fields.
        form="new-venue"
        schema={venueSchema}
        initial={{ name: "", city: "", timezone: ownTimeZone() ?? "" }}
        submitLabel="Add venue"
        onSubmit={async (venue) => {
          await read(api.POST("/api/v1/organiser/venues", { body: venue }));
          setAdded([...added, venue.name]);
          router.refresh();
        }}
      >
        {(field) => (
          <>
            <TextField label="Name" {...field("name")} />
            <TextField label="City" autoComplete="address-level2" {...field("city")} />
            <SelectField
              label="Time zone"
              hint="Every time that you type for this venue is the time on its own clock."
              placeholder="Choose one"
              options={timeZones().map((zone) => ({
                value: zone,
                label: zone.replaceAll("_", " "),
              }))}
              {...field("timezone")}
            />
          </>
        )}
      </ApiForm>
    </div>
  );
}

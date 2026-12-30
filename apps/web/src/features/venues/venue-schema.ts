import { z } from "zod";

import { text } from "@/features/forms/rules";

/** The same limits as "NewVenue" in the API. */
export const venueSchema = z.object({
  name: text({ min: 2, max: 120 }),
  city: text({ min: 2, max: 80 }),
  timezone: z.string().min(1, "Choose a time zone"),
});

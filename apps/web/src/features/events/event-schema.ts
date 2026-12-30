import type { Category } from "@aasan/contracts";
import { z } from "zod";

import { text } from "@/features/forms/rules";
import { isCategory } from "@/lib/categories";

const localTime = z
  .string()
  .regex(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?$/, "Choose a date and time");

const category = z.string().transform((typed, context): Category => {
  if (isCategory(typed)) return typed;
  context.addIssue({ code: "custom", message: "Choose a kind of event" });
  return z.NEVER;
});

// Both times are on the clock at the same place, so they can be compared as they are.
const clock = (local: string) => Date.parse(`${local}Z`);

/** The same rules as "EventDraft" in the API, which checks everything again. */
export const eventSchema = z
  .object({
    title: text({ min: 3, max: 120 }),
    description: text({ max: 5000 }),
    category,
    venue_id: z.string().min(1, "Choose a venue"),
    starts_at_local: localTime,
    sales_open_at_local: localTime,
  })
  .refine((event) => !(clock(event.sales_open_at_local) >= clock(event.starts_at_local)), {
    path: ["sales_open_at_local"],
    message: "Sales must open before the event starts",
  });

export type EventValues = z.input<typeof eventSchema>;
export type CheckedEvent = z.output<typeof eventSchema>;

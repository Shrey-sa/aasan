import { z } from "zod";

import { text } from "@/features/forms/rules";

/** The same limits as "Application" and "Rejection" in the API. */
export const applicationSchema = z.object({ name: text({ min: 3, max: 100 }) });
export const rejectionSchema = z.object({ reason: text({ min: 3, max: 500 }) });

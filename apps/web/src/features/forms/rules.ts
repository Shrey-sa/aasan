import { z } from "zod";

/** Text with the limits of the API, which also removes the spaces at both ends first. */
export function text({ min = 0, max }: { min?: number; max: number }) {
  // The API counts characters as people do. "length" would count one emoji as two.
  const count = (value: string) => [...value].length;
  return z
    .string()
    .trim()
    .refine((value) => count(value) >= min, `Use at least ${min} characters`)
    .refine((value) => count(value) <= max, `Use at most ${max} characters`);
}

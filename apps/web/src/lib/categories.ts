import type { Category } from "@aasan/contracts";

/** A new category in the API is a type error here until it has a name. */
export const CATEGORY_NAMES: Record<Category, string> = {
  music: "Music",
  comedy: "Comedy",
  theatre: "Theatre",
  sports: "Sports",
  workshop: "Workshops",
};

export function isCategory(typed: unknown): typed is Category {
  return typeof typed === "string" && Object.hasOwn(CATEGORY_NAMES, typed);
}

// The API as TypeScript sees it. schema.ts is generated, so never edit it by hand:
// run "make contracts" after changing the API.
import createClient, { type ClientOptions } from "openapi-fetch";

import type { components, paths } from "./schema";

type Schemas = components["schemas"];

export type ErrorResponse = Schemas["ErrorResponse"];
export type EventDetail = Schemas["EventDetail"];
export type EventSummary = Schemas["EventSummary"];

export function createApiClient(options: ClientOptions) {
  return createClient<paths>(options);
}

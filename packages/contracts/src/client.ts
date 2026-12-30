// The API as TypeScript sees it. schema.ts is generated, so never edit it by hand:
// run "make contracts" after changing the API.
import createClient, { type Client, type ClientOptions } from "openapi-fetch";

import type { components, paths } from "./schema";

type Schemas = components["schemas"];

export type Category = Schemas["Category"];
export type CurrentUser = Schemas["Me"];
export type ErrorResponse = Schemas["ErrorResponse"];
export type EventDetail = Schemas["EventDetail"];
export type DayWithEvents = Schemas["DayWithEvents"];
export type EventStatus = Schemas["EventStatus"];
export type EventSummary = Schemas["EventSummary"];
export type OrganiserStatus = Schemas["OrganiserStatus"];
export type Role = Schemas["Role"];

export type ApiClient = Client<paths>;

export function createApiClient(options: ClientOptions): ApiClient {
  return createClient<paths>(options);
}

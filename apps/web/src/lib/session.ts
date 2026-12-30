import "server-only";

import { type ApiClient, createApiClient, type CurrentUser, type Role } from "@aasan/contracts";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { cache } from "react";

import { ApiError, read } from "./api";
import { signInAddress } from "./sign-in";

const SESSION_COOKIE = "aasan_session";

/** The client for pages rendered on the server. It acts as the visitor who asked for the page. */
export async function serverApi(): Promise<ApiClient> {
  const session = (await cookies()).get(SESSION_COOKIE);
  return createApiClient({
    baseUrl: process.env.AASAN_API_URL ?? "http://localhost:8000",
    headers: session ? { Cookie: `${SESSION_COOKIE}=${session.value}` } : {},
    // One visitor's answer must never be shown to another.
    cache: "no-store",
  });
}

/** Who is visiting, or null. Asks the API once for each page, however often it is called. */
export const getCurrentUser = cache(async (): Promise<CurrentUser | null> => {
  if (!(await cookies()).get(SESSION_COOKIE)) return null;
  try {
    return await read((await serverApi()).GET("/api/v1/me"));
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
});

/**
 * Let only signed-in people continue, and only those with the role if one is given.
 *
 * This decides what to show. The API checks again before it gives or changes anything.
 */
export async function requireUser(returnTo: string, role?: Role): Promise<CurrentUser> {
  const user = await getCurrentUser();
  if (!user) redirect(signInAddress(returnTo));
  if (role && !user.roles.includes(role)) redirect("/no-access");
  return user;
}

/** Show the "not found" page when the API knows no such thing, instead of an error. */
export async function orNotFound<T>(answer: Promise<T>): Promise<T> {
  try {
    return await answer;
  } catch (error) {
    // 422 means that the address does not even contain an ID.
    if (error instanceof ApiError && [404, 422].includes(error.status)) notFound();
    throw error;
  }
}

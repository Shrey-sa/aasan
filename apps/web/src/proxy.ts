import { type NextRequest, NextResponse } from "next/server";

/**
 * Forwards /api to the API, so that the browser talks to one address only.
 *
 * The session cookie then belongs to this site, and no other site needs access to the API.
 * Nginx takes over in stage 5.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const api = process.env.AASAN_API_URL ?? "http://localhost:8000";
  return NextResponse.rewrite(new URL(`${pathname}${search}`, api));
}

export const config = { matcher: "/api/:path*" };

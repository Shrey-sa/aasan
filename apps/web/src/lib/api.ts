import { type ApiClient, createApiClient, type ErrorResponse } from "@aasan/contracts";

/** A request that did not work, in the one shape that every screen handles. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | undefined;
  readonly fields: Record<string, string>;
  /** Next.js hides the details of server errors from the browser, but passes this on. */
  readonly digest: string | undefined;

  constructor(problem: {
    status: number;
    code: string;
    message: string;
    requestId?: string | undefined;
    fields?: Record<string, string> | null | undefined;
  }) {
    super(problem.message);
    this.name = "ApiError";
    this.status = problem.status;
    this.code = problem.code;
    this.requestId = problem.requestId;
    this.digest = problem.requestId;
    this.fields = problem.fields ?? {};
  }
}

const READING_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

interface BrowserApiOptions {
  csrfToken: string | null;
  fetch?: typeof fetch;
  baseUrl?: string;
}

/** The client for components in the browser. Its changes prove that our page sent them. */
export function createBrowserApi({ csrfToken, ...options }: BrowserApiOptions): ApiClient {
  const api = createApiClient(options);
  api.use({
    onRequest({ request }) {
      if (csrfToken && !READING_METHODS.has(request.method)) {
        request.headers.set("X-CSRF-Token", csrfToken);
      }
    },
  });
  return api;
}

type Answer<T> = { data?: T; error?: unknown; response: Response };

/** Wait for an answer and return its data, or throw an ApiError. */
export async function read<T>(call: Promise<Answer<T>>): Promise<T> {
  let answer: Answer<T>;
  try {
    answer = await call;
  } catch (cause) {
    const error = new ApiError({
      status: 0,
      code: "unreachable",
      message: "Aasan cannot be reached. Check your connection and try again.",
    });
    error.cause = cause;
    throw error;
  }

  const { data, error, response } = answer;
  if (response.ok) return data as T;
  if (isOurError(error)) {
    const { code, message, request_id, fields } = error.error;
    throw new ApiError({ status: response.status, code, message, requestId: request_id, fields });
  }
  throw new ApiError({
    status: response.status,
    code: "unexpected",
    message: "Something went wrong on our side. Please try again.",
    requestId: response.headers.get("X-Request-ID") ?? undefined,
  });
}

function isOurError(body: unknown): body is ErrorResponse {
  return typeof (body as ErrorResponse | undefined)?.error?.code === "string";
}

/**
 * Whether signing in again solves it: the session ended, or another tab started a new one,
 * so that this page holds the old secret for changes.
 */
export function needsSignIn(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 401 || error.code === "csrf_failed");
}

/** The ID that finds a failed request in our logs. It also works in the browser. */
export function requestIdOf(error: unknown): string | undefined {
  const digest = (error as { digest?: unknown } | null)?.digest;
  return typeof digest === "string" ? digest : undefined;
}

"use client";

import { usePathname } from "next/navigation";

import { needsSignIn, requestIdOf } from "@/lib/api";
import { signInAddress } from "@/lib/sign-in";

interface Props {
  error: Error;
  /** Say that signing in again brings back what they typed. */
  isTextKept?: boolean;
}

/** Why something that the person asked for did not happen, and what they can do now. */
export function Problem({ error, isTextKept = false }: Props) {
  const pathname = usePathname();
  const requestId = requestIdOf(error);

  return (
    <div role="alert" className="grid gap-1 border-l-8 border-danger bg-wash px-5 py-4">
      {needsSignIn(error) ? (
        <p>
          You were signed out. {isTextKept && "What you typed is kept in this tab. "}
          {/* An ordinary link, because the address belongs to the API. */}
          <a href={signInAddress(pathname)} className="font-bold underline underline-offset-4">
            Sign in again
          </a>
        </p>
      ) : (
        <>
          <p className="font-medium">{error.message}</p>
          {requestId && (
            <p className="text-base text-ink-soft">
              If you contact us, mention <code className="select-all">{requestId}</code>
            </p>
          )}
        </>
      )}
    </div>
  );
}

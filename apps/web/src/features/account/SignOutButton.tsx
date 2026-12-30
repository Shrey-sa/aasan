"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/Button";
import { ApiError, read } from "@/lib/api";
import { useApi } from "@/lib/current-user";
import { forgetDrafts } from "@/lib/drafts";

/** Signs out here, or in every browser, for example after losing a phone. */
export function SignOutButton({ everywhere = false }: { everywhere?: boolean }) {
  const api = useApi();
  const router = useRouter();
  const [state, setState] = useState<"ready" | "busy" | "failed">("ready");

  async function signOut() {
    setState("busy");
    try {
      await read(api.POST(everywhere ? "/api/v1/auth/logout-all" : "/api/v1/auth/logout"));
    } catch (error) {
      // 401 means that the session had already ended, which is what they wanted.
      if (!(error instanceof ApiError && error.status === 401)) {
        setState("failed");
        return;
      }
    }
    forgetDrafts(); // The next person at this computer must not find them.
    router.replace("/");
    router.refresh(); // Forget the pages that were rendered for this person.
  }

  return (
    <div className="grid justify-items-start gap-2">
      <Button variant="secondary" busy={state === "busy"} onClick={signOut}>
        {everywhere ? "Sign out of every browser" : "Sign out"}
      </Button>
      {state === "failed" && (
        <p role="alert" className="font-medium text-danger">
          That did not work. You are still signed in, so please try again.
        </p>
      )}
    </div>
  );
}

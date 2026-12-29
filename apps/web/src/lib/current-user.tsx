"use client";

import type { ApiClient, CurrentUser } from "@aasan/contracts";
import { createContext, type ReactNode, useContext, useMemo } from "react";

import { createBrowserApi } from "./api";

interface Visit {
  user: CurrentUser | null;
  api: ApiClient;
}

const VisitContext = createContext<Visit | null>(null);

interface Props {
  user: CurrentUser | null;
  /** Tests pass a client of their own. */
  api?: ApiClient;
  children: ReactNode;
}

/** Tells every component in the browser who is visiting, and how to reach the API. */
export function CurrentUserProvider({ user, api, children }: Props) {
  const visit = useMemo(
    () => ({ user, api: api ?? createBrowserApi({ csrfToken: user?.csrf_token ?? null }) }),
    [user, api],
  );
  return <VisitContext value={visit}>{children}</VisitContext>;
}

function useVisit(): Visit {
  const visit = useContext(VisitContext);
  if (!visit) throw new Error("Put this component inside CurrentUserProvider");
  return visit;
}

export const useCurrentUser = () => useVisit().user;

export const useApi = () => useVisit().api;

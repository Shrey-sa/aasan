import type { ReactNode } from "react";

import { getCurrentUser } from "@/lib/session";

/** Every page in this area shows on whose behalf the person is working. */
export default async function OrganiserLayout({ children }: { children: ReactNode }) {
  const organiser = (await getCurrentUser())?.organiser;
  return (
    <>
      {organiser && <p className="mb-2 font-medium text-ink-soft">{organiser.name}</p>}
      {children}
    </>
  );
}

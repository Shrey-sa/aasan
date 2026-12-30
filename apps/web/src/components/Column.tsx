import type { ReactNode } from "react";

/** The normal width and space around a page's content. */
export function Column({ children }: { children: ReactNode }) {
  return <div className="mx-auto max-w-7xl px-5 pt-8 pb-20 sm:px-8">{children}</div>;
}

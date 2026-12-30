import type { ReactNode } from "react";

import { Column } from "@/components/Column";

/** Pages with normal margins. The folder's name is not part of any address. */
export default function ColumnLayout({ children }: { children: ReactNode }) {
  return <Column>{children}</Column>;
}

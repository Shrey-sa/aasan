import "@/styles/fonts";
import "@/styles/globals.css";

import type { Metadata } from "next";
import type { ReactNode } from "react";

import { SiteHeader } from "@/features/site/SiteHeader";
import { CurrentUserProvider } from "@/lib/current-user";
import { getCurrentUser } from "@/lib/session";

export const metadata: Metadata = {
  title: { default: "Aasan", template: "%s | Aasan" },
  description: "Tickets for concerts, comedy, theatre, sports and workshops",
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  // Public pages stay open while sign-in is not working. Private pages ask again themselves.
  const user = await getCurrentUser().catch(() => null);

  return (
    <html lang="en">
      <body>
        <CurrentUserProvider user={user}>
          <SiteHeader user={user} />
          <main className="mx-auto max-w-7xl px-5 pt-8 pb-20 sm:px-8">{children}</main>
        </CurrentUserProvider>
      </body>
    </html>
  );
}

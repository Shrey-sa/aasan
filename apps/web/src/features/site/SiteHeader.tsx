import type { CurrentUser } from "@aasan/contracts";
import Link from "next/link";

import { SignInLink } from "./SignInLink";

export function SiteHeader({ user }: { user: CurrentUser | null }) {
  const links = [
    { href: "/", name: "What’s on" },
    ...(user?.roles.includes("organiser")
      ? [{ href: "/organiser/events", name: "Your events" }]
      : []),
    ...(user?.roles.includes("admin") ? [{ href: "/admin/organisers", name: "Applications" }] : []),
    ...(user ? [{ href: "/account", name: user.display_name }] : []),
  ];

  return (
    <header className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-8 gap-y-3 px-5 py-5 sm:px-8">
      <Link href="/" className="mr-auto font-display text-4xl/none font-bold">
        Aasan
      </Link>
      <nav aria-label="Main">
        <ul className="flex flex-wrap items-center gap-x-8 gap-y-2 font-medium">
          {links.map(({ href, name }) => (
            <li key={href}>
              <Link href={href} className="inline-block py-2 underline-offset-4 hover:underline">
                {name}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {!user && <SignInLink />}
    </header>
  );
}

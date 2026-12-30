"use client";

import { usePathname } from "next/navigation";

import { buttonStyle } from "@/components/Button";
import { signInAddress } from "@/lib/sign-in";

/** Leads back to this page afterwards. */
export function SignInLink() {
  // An ordinary link, because the address belongs to the API and not to this app.
  return (
    <a href={signInAddress(usePathname())} className={buttonStyle()}>
      Sign in
    </a>
  );
}

import clsx from "clsx";
import Link from "next/link";
import type { ComponentProps, MouseEvent } from "react";

const VARIANTS = {
  primary: "border-ink bg-ink text-paper hover:bg-ink/85",
  secondary: "border-ink bg-paper text-ink hover:bg-wash",
  danger: "border-danger bg-danger text-paper hover:bg-danger/85",
};

export type ButtonVariant = keyof typeof VARIANTS;

export function buttonStyle(variant: ButtonVariant = "primary") {
  return clsx(
    "inline-flex items-center justify-center border-2 px-6 pt-3 pb-2 font-display text-2xl/none font-bold",
    "transition-colors outline-ink disabled:opacity-50 aria-busy:cursor-progress aria-busy:opacity-60",
    VARIANTS[variant],
  );
}

type ButtonProps = ComponentProps<"button"> & {
  variant?: ButtonVariant | undefined;
  /** Work is in progress, so further clicks do nothing. */
  busy?: boolean;
};

export function Button({ variant, busy = false, className, onClick, ...props }: ButtonProps) {
  // "disabled" would take the focus away from somebody who has just pressed the button.
  function ignoreWhenBusy(event: MouseEvent<HTMLButtonElement>) {
    if (busy) event.preventDefault();
    else onClick?.(event);
  }

  return (
    <button
      type="button"
      {...props}
      className={clsx(buttonStyle(variant), className)}
      aria-busy={busy}
      aria-disabled={busy}
      onClick={ignoreWhenBusy}
    />
  );
}

type ButtonLinkProps = ComponentProps<typeof Link> & { variant?: ButtonVariant };

/** Looks like a button, but goes somewhere. */
export function ButtonLink({ variant, className, ...props }: ButtonLinkProps) {
  return <Link {...props} className={clsx(buttonStyle(variant), className)} />;
}

"use client";

import { useRouter } from "next/navigation";
import { type ReactNode, useState } from "react";

import { Button, type ButtonVariant } from "@/components/Button";
import { Dialog } from "@/components/Dialog";

import { Problem } from "./Problem";

interface Props {
  /** The button on the page. */
  label: string;
  /** Tells several buttons with the same label apart, for screen readers. */
  accessibleLabel?: string;
  variant?: ButtonVariant | undefined;
  title: string;
  /** What will happen, before they decide. */
  children: ReactNode;
  confirmLabel: string;
  closeLabel: string;
  /** Throws an ApiError when it did not work. */
  action: () => Promise<unknown>;
}

/** A button for something that matters: it explains and asks before it acts. */
export function ConfirmAction({
  label,
  accessibleLabel,
  variant,
  title,
  children,
  confirmLabel,
  closeLabel,
  action,
}: Props) {
  const router = useRouter();
  const [isOpen, setIsOpen] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  function open() {
    setIsBusy(false);
    setIsOpen(true);
  }

  function close() {
    setIsOpen(false);
    setError(null);
  }

  async function confirm() {
    setIsBusy(true);
    setError(null);
    try {
      await action();
      close(); // The button stays busy, so a second click on it does nothing.
      router.refresh(); // Show the page as it is now.
    } catch (cause) {
      setError(cause as Error);
      setIsBusy(false);
    }
  }

  return (
    <>
      <Button variant={variant} aria-label={accessibleLabel} onClick={open}>
        {label}
      </Button>
      <Dialog
        open={isOpen}
        title={title}
        onClose={close}
        actions={
          <>
            <Button variant="secondary" onClick={close}>
              {closeLabel}
            </Button>
            <Button variant={variant} busy={isBusy} onClick={confirm}>
              {confirmLabel}
            </Button>
          </>
        }
      >
        <div className="grid gap-4">
          {children}
          {error && <Problem error={error} />}
        </div>
      </Dialog>
    </>
  );
}

"use client";

import { type ReactNode, useEffect, useId, useRef } from "react";

interface Props {
  open: boolean;
  title: string;
  /** Called when the person closes it, also with the Escape key. */
  onClose: () => void;
  children: ReactNode;
  actions?: ReactNode;
}

/**
 * Asks something before the person continues.
 *
 * The browser's own dialog keeps the focus inside and gives it back afterwards.
 */
export function Dialog({ open, title, onClose, children, actions }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    if (open) ref.current?.showModal();
    else ref.current?.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault(); // The owner of "open" decides, so that both always agree.
        onClose();
      }}
      className="m-auto w-full max-w-lg bg-paper p-8 text-ink backdrop:bg-ink/60"
    >
      <h2 id={titleId} className="font-display text-4xl/none font-semibold">
        {title}
      </h2>
      <div className="mt-4">{children}</div>
      {actions && <div className="mt-8 flex flex-wrap justify-end gap-3">{actions}</div>}
    </dialog>
  );
}

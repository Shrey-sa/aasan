import clsx from "clsx";
import type { ReactNode } from "react";

import { Button } from "./Button";

/** Grey space where content will appear. Put it inside Loading. */
export function Skeleton({ className }: { className?: string }) {
  return <div className={clsx("animate-pulse bg-line/70", className)} />;
}

/** Hides the grey shapes from screen readers and says in words what is happening. */
export function Loading({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="status">
      <span className="sr-only">{label}</span>
      <div aria-hidden>{children}</div>
    </div>
  );
}

interface MessageProps {
  title: string;
  children: ReactNode;
}

export function EmptyState({ title, children, action }: MessageProps & { action?: ReactNode }) {
  return (
    <div className="grid justify-items-start gap-3 bg-wash p-8">
      <h2 className="font-display text-3xl/none font-semibold">{title}</h2>
      <p className="max-w-prose">{children}</p>
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

interface ErrorStateProps extends MessageProps {
  /** Finds this request in our logs. */
  requestId?: string | undefined;
  onRetry?: () => void;
}

export function ErrorState({ title, children, requestId, onRetry }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="grid justify-items-start gap-3 border-l-8 border-danger bg-wash p-8"
    >
      <h2 className="font-display text-3xl/none font-semibold">{title}</h2>
      <p className="max-w-prose">{children}</p>
      {requestId && (
        <p className="text-base text-ink-soft">
          If you contact us, mention <code className="select-all">{requestId}</code>
        </p>
      )}
      {onRetry && (
        <Button variant="secondary" onClick={onRetry} className="mt-2">
          Try again
        </Button>
      )}
    </div>
  );
}

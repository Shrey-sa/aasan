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
  /** Nothing else is on the page, so this title is its main heading. */
  isWholePage?: boolean;
  children: ReactNode;
}

function MessageTitle({ title, isWholePage = false }: Pick<MessageProps, "title" | "isWholePage">) {
  const Heading = isWholePage ? "h1" : "h2";
  return <Heading className="font-display text-3xl/none font-semibold">{title}</Heading>;
}

export function EmptyState({
  children,
  action,
  ...heading
}: MessageProps & { action?: ReactNode }) {
  return (
    <div className="grid justify-items-start gap-3 bg-wash p-8">
      <MessageTitle {...heading} />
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

export function ErrorState({ children, requestId, onRetry, ...heading }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="grid justify-items-start gap-3 border-l-8 border-danger bg-wash p-8"
    >
      <MessageTitle {...heading} />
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

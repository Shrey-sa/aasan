"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { type FormEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { useForm, type UseFormRegisterReturn } from "react-hook-form";
import type { ZodType } from "zod";

import { Button, type ButtonVariant } from "@/components/Button";
import { ApiError, needsSignIn } from "@/lib/api";
import { useCurrentUser } from "@/lib/current-user";
import { keepDraft, takeDraft } from "@/lib/drafts";

import { Problem } from "./Problem";

type Typed = Record<string, string>;
type FieldProps = UseFormRegisterReturn & { error: string | undefined };

interface Props<Values extends Typed, Checked> {
  /** Names what is being filled in, to find a kept draft again: "new-event". */
  form: string;
  schema: ZodType<Checked, Values>;
  /** One value for each field, in the order in which they appear. */
  initial: Values;
  /** Throws an ApiError when it did not work. */
  onSubmit: (checked: Checked) => Promise<void>;
  submitLabel: string;
  submitVariant?: ButtonVariant | undefined;
  /** Shown afterwards. Leave it out if another page follows. */
  doneMessage?: string;
  /** Other buttons, beside the one that sends the form. */
  actions?: ReactNode;
  children: (field: (name: keyof Values & string) => FieldProps) => ReactNode;
}

/**
 * A form that sends something to the API. Every form on Aasan behaves the same:
 * it is sent once, problems appear beside their fields, and typed text is never lost.
 */
export function ApiForm<Values extends Typed, Checked>({
  form,
  schema,
  initial,
  onSubmit,
  submitLabel,
  submitVariant,
  doneMessage,
  actions,
  children,
}: Props<Values, Checked>) {
  const userId = useCurrentUser()?.user_id ?? "";
  const { register, handleSubmit, reset, getValues, setError, formState } = useForm<
    Typed,
    unknown,
    Checked
  >({
    defaultValues: initial,
    resolver: zodResolver(schema as unknown as ZodType<Checked, Typed>),
  });
  const [phase, setPhase] = useState<"ready" | "sending" | "sent">("ready");
  const [problem, setProblem] = useState<{ error: Error; isTextKept: boolean } | null>(null);
  const [isRestored, setIsRestored] = useState(false);
  // The second click of a double click comes before React has drawn the first one.
  const isLocked = useRef(false);

  useEffect(() => {
    const kept = takeDraft({ userId, form });
    if (!kept) return;
    reset(kept, { keepDefaultValues: true });
    // Only the browser has the draft, so it cannot be part of the first drawing.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setIsRestored(true);
  }, [userId, form, reset]);

  async function send(checked: Checked) {
    setPhase("sending");
    try {
      await onSubmit(checked);
      setPhase("sent"); // It stays locked until they change something.
      setIsRestored(false);
    } catch (error) {
      isLocked.current = false;
      setPhase("ready");
      show(error instanceof Error ? error : new Error("Something went wrong. Please try again."));
    }
  }

  function show(error: Error) {
    const fields = error instanceof ApiError ? error.fields : {};
    const known = Object.keys(initial).filter((name) => fields[name] && isOnScreen(name));
    known.forEach((name, i) =>
      setError(name, { message: fields[name] ?? "" }, { shouldFocus: i === 0 }),
    );
    if (known.length > 0) return;
    const isTextKept = needsSignIn(error) && keepDraft({ userId, form }, getValues());
    setProblem({ error, isTextKept });
  }

  const formRef = useRef<HTMLFormElement>(null);
  const isOnScreen = (name: string) => formRef.current?.elements.namedItem(name) != null;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (isLocked.current) return;
    isLocked.current = true;
    setProblem(null);
    void handleSubmit(send, () => {
      isLocked.current = false;
    })();
  }

  function allowAgain() {
    if (phase !== "sent") return;
    isLocked.current = false;
    setPhase("ready");
  }

  return (
    // "noValidate": our own messages say more than those of the browser.
    <form
      ref={formRef}
      noValidate
      onSubmit={submit}
      onChange={allowAgain}
      className="grid max-w-prose gap-6"
    >
      {isRestored && (
        <p role="status" className="bg-wash px-5 py-4 font-medium">
          We kept what you typed. Check it, then send it again.
        </p>
      )}
      {children((name) => ({ ...register(name), error: formState.errors[name]?.message }))}
      {problem && <Problem {...problem} />}
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <Button
          type="submit"
          variant={submitVariant}
          busy={phase === "sending" || (phase === "sent" && !doneMessage)}
        >
          {submitLabel}
        </Button>
        {actions}
        <p role="status" className="font-medium">
          {phase === "sent" && doneMessage}
        </p>
      </div>
    </form>
  );
}

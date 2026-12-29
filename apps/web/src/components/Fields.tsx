import clsx from "clsx";
import { type ComponentProps, type ReactNode, useId } from "react";

interface FieldTexts {
  label: string;
  hint?: string | undefined;
  error?: string | undefined;
}

interface ControlProps {
  id: string;
  className: string;
  "aria-invalid": boolean;
  "aria-describedby": string | undefined;
}

/** The label, hint and problem around any control, connected for screen readers. */
function Field({
  label,
  hint,
  error,
  children,
}: FieldTexts & { children: (control: ControlProps) => ReactNode }) {
  const id = useId();
  const errorId = `${id}-error`;
  const hintId = `${id}-hint`;

  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="font-bold">
        {label}
      </label>
      {children({
        id,
        className: clsx(
          "w-full border-2 bg-paper px-3 py-2 disabled:bg-wash disabled:text-ink-soft",
          error ? "border-danger" : "border-ink",
        ),
        "aria-invalid": Boolean(error),
        "aria-describedby": clsx(error && errorId, hint && hintId) || undefined,
      })}
      {error && (
        <p id={errorId} className="font-medium text-danger">
          {error}
        </p>
      )}
      {hint && (
        <p id={hintId} className="text-base text-ink-soft">
          {hint}
        </p>
      )}
    </div>
  );
}

export function TextField({ label, hint, error, ...props }: FieldTexts & ComponentProps<"input">) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(control) => <input type="text" {...props} {...control} />}
    </Field>
  );
}

/** Asks for the time on the clock at a venue. The API turns it into a real moment. */
export function DateTimeField(props: FieldTexts & ComponentProps<"input">) {
  return <TextField {...props} type="datetime-local" />;
}

export function TextAreaField({
  label,
  hint,
  error,
  ...props
}: FieldTexts & ComponentProps<"textarea">) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(control) => <textarea rows={6} {...props} {...control} />}
    </Field>
  );
}

interface SelectFieldProps extends FieldTexts, ComponentProps<"select"> {
  options: { value: string; label: string }[];
  placeholder?: string;
}

export function SelectField({
  label,
  hint,
  error,
  options,
  placeholder,
  ...props
}: SelectFieldProps) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(control) => (
        <select {...props} {...control}>
          {placeholder && <option value="">{placeholder}</option>}
          {options.map(({ value, label }) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
}

import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";

// Figma · Field: etiqueta, control de 48 px, ayuda o error.
interface Base {
  label: string;
  help?: ReactNode;
  error?: string | null;
  wide?: boolean;
}

function Wrap({ id, label, help, error, wide, children }: Base & { id: string; children: ReactNode }) {
  return (
    <div className={["field", error ? "field--error" : "", wide ? "field--wide" : ""].join(" ")}>
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      {children}
      {(error || help) && (
        <p className="field__help" id={`${id}-help`} role={error ? "alert" : undefined}>
          {error || help}
        </p>
      )}
    </div>
  );
}

export function TextField({ label, help, error, wide, ...rest }: Base & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <Wrap id={id} label={label} help={help} error={error} wide={wide}>
      <input id={id} className="field__control" aria-invalid={!!error} aria-describedby={help || error ? `${id}-help` : undefined} {...rest} />
    </Wrap>
  );
}

export function SelectField({ label, help, error, wide, children, ...rest }: Base & SelectHTMLAttributes<HTMLSelectElement>) {
  const id = useId();
  return (
    <Wrap id={id} label={label} help={help} error={error} wide={wide}>
      <select id={id} className="field__control" aria-invalid={!!error} aria-describedby={help || error ? `${id}-help` : undefined} {...rest}>
        {children}
      </select>
    </Wrap>
  );
}

export function TextAreaField({ label, help, error, wide, ...rest }: Base & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const id = useId();
  return (
    <Wrap id={id} label={label} help={help} error={error} wide={wide}>
      <textarea id={id} className="field__control" aria-invalid={!!error} aria-describedby={help || error ? `${id}-help` : undefined} {...rest} />
    </Wrap>
  );
}

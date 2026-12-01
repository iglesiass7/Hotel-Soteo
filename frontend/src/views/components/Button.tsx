import type { ButtonHTMLAttributes } from "react";
import { Link } from "react-router-dom";

// Figma · Button (Tone=Primary|Secondary|Gold). "outline" = acción de fila (Record/Row · Acción 48px).
type Tone = "primary" | "secondary" | "gold" | "outline";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  tone?: Tone;
  block?: boolean;
  busy?: boolean;
}

function cls(tone: Tone, block?: boolean, extra?: string) {
  const t = tone === "outline" ? "btn--outline-bordo" : `btn--${tone}`;
  return ["btn", t, block ? "btn--block" : "", extra ?? ""].filter(Boolean).join(" ");
}

export function Button({ tone = "primary", block, busy, className, children, disabled, type = "button", ...rest }: Props) {
  return (
    <button type={type} className={cls(tone, block, className)} disabled={disabled || busy} aria-busy={busy || undefined} {...rest}>
      {busy ? "Procesando…" : children}
    </button>
  );
}

export function ButtonLink({ to, tone = "primary", block, children }: { to: string; tone?: Tone; block?: boolean; children: React.ReactNode }) {
  return (
    <Link to={to} className={cls(tone, block)}>
      {children}
    </Link>
  );
}

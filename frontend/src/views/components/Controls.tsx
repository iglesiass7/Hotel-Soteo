import { useEffect, useRef, type ReactNode } from "react";
import { Button } from "./Button";

// Figma · Checkbox
export function Checkbox({ label, checked, onChange, disabled }: { label: string; checked: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <label className="checkbox">
      <input type="checkbox" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span>{label}</span>
    </label>
  );
}

// Figma · Toggle / Notifications
export function Toggle({ checked, onChange, labelOn = "Activados", labelOff = "Desactivados", disabled, ariaLabel }: {
  checked: boolean; onChange: (v: boolean) => void; labelOn?: string; labelOff?: string; disabled?: boolean; ariaLabel: string;
}) {
  return (
    <button type="button" role="switch" aria-checked={checked} aria-label={ariaLabel} className="toggle" disabled={disabled} onClick={() => onChange(!checked)}>
      <span>{checked ? "ON" : "OFF"}</span>
      <span>{checked ? labelOn : labelOff}</span>
    </button>
  );
}

// Botones segmentados (Secciones del día, filtros)
export function Segmented<T extends string>({ options, value, onChange, label }: { options: { value: T; label: string }[]; value: T; onChange: (v: T) => void; label: string }) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" className={`btn ${o.value === value ? "btn--primary" : "btn--secondary"}`} aria-pressed={o.value === value} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

// Confirmación para acciones sensibles (prevención de errores)
export function ConfirmDialog({ open, title, children, confirmLabel, onConfirm, onCancel, busy }: {
  open: boolean; title: string; children?: ReactNode; confirmLabel: string; onConfirm: () => void; onCancel: () => void; busy?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    ref.current?.querySelector<HTMLButtonElement>("button")?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onCancel();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onCancel]);
  if (!open) return null;
  return (
    <div className="dialog-backdrop" onClick={onCancel}>
      <div className="dialog" role="dialog" aria-modal="true" aria-label={title} ref={ref} onClick={(e) => e.stopPropagation()}>
        <h2 className="card__title">{title}</h2>
        {children}
        <div className="btn-row btn-row--stack">
          <Button tone="secondary" onClick={onCancel}>Cancelar</Button>
          <Button onClick={onConfirm} busy={busy}>{confirmLabel}</Button>
        </div>
      </div>
    </div>
  );
}

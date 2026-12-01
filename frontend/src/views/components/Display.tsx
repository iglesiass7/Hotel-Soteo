import type { ReactNode } from "react";
import { actorText, historyLabel, time } from "../../controllers/format";
import type { HistoryEntry } from "../../models/types";

// Figma · Status / Label
export function StatusBadge({ children, tone = "bordo" }: { children: ReactNode; tone?: "bordo" | "neutral" | "gold" }) {
  return <span className={`status${tone === "bordo" ? "" : ` status--${tone}`}`}>{children}</span>;
}

// Figma · Metric / Card
export function MetricCard({ label, value, detail }: { label: string; value: ReactNode; detail?: ReactNode }) {
  return (
    <div className="metric">
      <p className="metric__label">{label}</p>
      <p className="metric__value">{value}</p>
      {detail && <p className="metric__detail">{detail}</p>}
    </div>
  );
}

// Figma · Record / Row (Desktop en fila, Mobile/Tablet como tarjeta)
export function RecordRow({ title, meta, status, actions }: { title: ReactNode; meta?: ReactNode; status?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="record">
      <div className="record__data">
        <p className="record__title">{title}</p>
        {meta && <p className="record__meta">{meta}</p>}
      </div>
      {status && <p className="record__status">{status}</p>}
      {actions && <div className="record__actions">{actions}</div>}
    </div>
  );
}

// Figma · Task / Card
export function TaskCard({ status, title, meta, detail, action }: { status: ReactNode; title: ReactNode; meta?: ReactNode; detail?: ReactNode; action?: ReactNode }) {
  return (
    <article className="task-card">
      <p className="task-card__status">{status}</p>
      <h3 className="task-card__title">{title}</h3>
      {meta && <p className="task-card__meta">{meta}</p>}
      {detail && <p className="task-card__detail">{detail}</p>}
      {action}
    </article>
  );
}

// Figma · History / Event
export function Timeline({ items }: { items: { title: ReactNode; detail?: ReactNode }[] }) {
  if (!items.length) return <p className="caption">Sin eventos registrados.</p>;
  return (
    <ol className="timeline">
      {items.map((it, i) => (
        <li key={i} className="timeline__item">
          <span className="timeline__title">{it.title}</span>
          {it.detail && <span className="timeline__detail">{it.detail}</span>}
        </li>
      ))}
    </ol>
  );
}

export function historyItems(history: HistoryEntry[] | null | undefined) {
  return (history ?? []).map((h) => ({
    title: `${time(h.at)} · ${historyLabel(h.event)}`,
    detail: [actorText(h.actor, h.name), h.detail ?? h.reason].filter(Boolean).join(" · "),
  }));
}

// Figma · Feedback / Banner
export function Banner({ title, children, tone = "attention" }: { title: ReactNode; children?: ReactNode; tone?: "attention" | "ok" }) {
  return (
    <div className={`banner${tone === "ok" ? " banner--ok" : ""}`} role={tone === "ok" ? "status" : undefined}>
      <p className="banner__title">{title}</p>
      {children && <div className="banner__body">{children}</div>}
    </div>
  );
}

// Figma · Feedback / Empty
export function EmptyState({ title, body, action }: { title: string; body?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <p className="empty__title">{title}</p>
      {body && <p className="empty__body">{body}</p>}
      {action}
    </div>
  );
}

export function ErrorBanner({ error }: { error: { message: string } | null | undefined }) {
  if (!error) return null;
  return (
    <div role="alert">
      <Banner title="No se pudo completar">{error.message}</Banner>
    </div>
  );
}

export function Loading({ text = "Cargando…" }: { text?: string }) {
  return (
    <p className="loading" role="status">
      {text}
    </p>
  );
}

export function Card({ title, children, actions }: { title?: ReactNode; children?: ReactNode; actions?: ReactNode }) {
  return (
    <section className="card">
      {title && <h2 className="card__title">{title}</h2>}
      {children}
      {actions && <div className="btn-row btn-row--stack">{actions}</div>}
    </section>
  );
}

export function KeyValues({ rows }: { rows: [ReactNode, ReactNode][] }) {
  return (
    <dl className="kv">
      {rows.map(([k, v], i) => (
        <div key={i} style={{ display: "contents" }}>
          <dt>{k}</dt>
          <dd>{v ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

// Datos de operación: etiqueta chica + valor, en dos columnas (una en móvil)
export function InfoGrid({ items }: { items: { label: string; value: ReactNode }[] }) {
  return (
    <div className="info-grid">
      {items.map((it) => (
        <div key={it.label} className="info-grid__item">
          <span className="info-grid__label">{it.label}</span>
          <span className="info-grid__value">{it.value ?? "—"}</span>
        </div>
      ))}
    </div>
  );
}

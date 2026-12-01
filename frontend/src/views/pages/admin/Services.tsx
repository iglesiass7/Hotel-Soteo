import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../../controllers/api";
import { plural, shortDay } from "../../../controllers/format";
import { useAction, useResource } from "../../../controllers/useResource";
import type { ServiceInfo } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, Card, ErrorBanner, Loading, RecordRow } from "../../components/Display";
import { Checkbox } from "../../components/Controls";
import { SelectField, TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";

interface Details {
  hours?: { open: string; close: string };
  included?: string;
  notes?: string;
  date_overrides?: Record<string, { closed: boolean; reason: string; hours?: { open: string; close: string } | null }>;
}

const todayIso = () => new Intl.DateTimeFormat("en-CA", { timeZone: "America/Argentina/Mendoza" }).format(new Date());

function todayStatus(d: Details) {
  const o = d.date_overrides?.[todayIso()];
  if (o?.closed) return "Cerrado hoy";
  if (o?.hours) return `Horario especial hoy ${o.hours.open}–${o.hours.close}`;
  return "Disponible hoy";
}

// S23 · Servicios y horarios
export default function Services() {
  const navigate = useNavigate();
  const { data, error, loading, reload } = useResource(() => api.get<(ServiceInfo & { reviewed_at: string | null })[]>("/v1/admin/services"), []);
  const services = (data ?? []).filter((s) => s.kind === "service" && s.slug !== "transfer");
  const [f, setF] = useState({ slug: "", on: todayIso(), closed: true, open: "", close: "", reason: "" });
  const [notice, setNotice] = useState<string | null>(null);
  const save = useAction(async () => {
    const hours = !f.closed && f.open && f.close ? { open: f.open, close: f.close } : null;
    await api.put(`/v1/admin/services/${f.slug}/date-overrides/${f.on}`, { closed: f.closed, reason: f.reason.trim(), hours });
    const title = services.find((s) => s.slug === f.slug)?.title ?? f.slug;
    setNotice(`Excepción guardada: ${title} · ${shortDay(f.on)}. El agente la informa desde ahora.`);
    setF({ ...f, reason: "" });
    await reload();
  });
  const pick = (slug: string) => { setF({ ...f, slug }); setNotice(null); window.scrollTo({ top: 0, behavior: "smooth" }); };

  return (
    <>
      <PageHeader eyebrow="Administración / Hotel Soteo" title="Servicios y horarios" subtitle="Administración · horario habitual y excepciones por fecha local" />
      {notice && <Banner tone="ok" title={notice} />}
      <Card title="Excepción de servicio">
        <div className="form-grid">
          <SelectField label="Servicio" value={f.slug} onChange={(e) => setF({ ...f, slug: e.target.value })} help="El traslado se configura por dirección en Combis">
            <option value="">Elegí…</option>
            {services.map((s) => <option key={s.slug} value={s.slug}>{s.title}</option>)}
          </SelectField>
          <TextField label="Fecha local del servicio" type="date" value={f.on} onChange={(e) => setF({ ...f, on: e.target.value })} help="Hora de Mendoza" />
          <TextField label="Abre" type="time" value={f.open} onChange={(e) => setF({ ...f, open: e.target.value })} disabled={f.closed} help="Solo si cambia el horario" />
          <TextField label="Cierra" type="time" value={f.close} onChange={(e) => setF({ ...f, close: e.target.value })} disabled={f.closed} />
          <TextField label="Motivo" placeholder="Mantenimiento programado" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} help="Queda registrado con tu usuario" />
        </div>
        <div style={{ margin: "var(--s16) 0" }}>
          <Checkbox label="Cerrado todo el día" checked={f.closed} onChange={(v) => setF({ ...f, closed: v })} />
        </div>
        <ErrorBanner error={save.error} />
        <div className="btn-row btn-row--stack">
          <Button busy={save.busy} disabled={!f.slug || !f.on || !f.reason.trim() || (!f.closed && (!f.open || !f.close))} onClick={() => void save.run()}>Guardar excepción</Button>
          <Button tone="secondary" onClick={() => navigate("/combis")}>Traslado por fecha</Button>
        </div>
      </Card>
      <ErrorBanner error={error} />
      <section className="records" aria-labelledby="registros">
        <h2 className="section-title" id="registros">Registros · {services.length}</h2>
        {loading && !data && <Loading />}
        {services.map((s) => {
          const d = s.details as Details;
          const upcoming = Object.entries(d.date_overrides ?? {}).filter(([day]) => day >= todayIso());
          return (
            <RecordRow key={s.slug} title={`${s.title}${d.included ? ` · ${d.included.split(/[:(]/)[0].trim().toLowerCase()}` : ""}`}
              meta={[d.hours && `${d.hours.open}–${d.hours.close}`, d.notes, upcoming.length && `${plural(upcoming.length, "excepción", "excepciones")} programada${upcoming.length === 1 ? "" : "s"}`].filter(Boolean).join(" · ")}
              status={todayStatus(d)} actions={<Button tone="outline" onClick={() => pick(s.slug)}>{upcoming.length ? "Editar excepción" : "Editar"}</Button>} />
          );
        })}
        <p className="caption">Mostrando {plural(services.length, "registro")}</p>
      </section>
    </>
  );
}

import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../../controllers/api";
import { LEAD_STATUS_LABEL, capitalize, dateTime, leadRef, plural } from "../../../controllers/format";
import { useResource } from "../../../controllers/useResource";
import type { Lead } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, EmptyState, ErrorBanner, KeyValues, Loading, RecordRow } from "../../components/Display";
import { PageHeader } from "../../components/Layout";

function meta(l: Lead) {
  if (!l.consent) return "Sin consentimiento · no se almacenó teléfono ni correo";
  return capitalize([l.budget && `presupuesto ${l.budget}`, "contacto autorizado", l.source === "room_service" ? "origen habitación" : "origen consulta pública"]
    .filter(Boolean).join(" · "));
}

// S12 · Oportunidades
export default function Leads() {
  const navigate = useNavigate();
  const [open, setOpen] = useState<number | null>(null);
  const { data, error, loading } = useResource(() => api.get<Lead[]>("/v1/reception/leads"), []);
  const rows = data ?? [];

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Oportunidades" subtitle="Consultas comerciales e intereses de mejora con consentimiento." />
      <Banner title="Revisar cupo y precio antes de ofrecer cambios">Registrar interés no cambia la habitación ni genera un cobro.</Banner>
      <ErrorBanner error={error} />
      <section className="records" aria-labelledby="registros">
        <h2 className="section-title" id="registros">Registros · {rows.length}</h2>
        {loading && <Loading />}
        {!loading && rows.length === 0 && <EmptyState title="Sin oportunidades" body="Cuando un huésped muestre interés, aparece acá." />}
        {rows.map((l) => (
          <div key={l.id} className="record-group">
            <RecordRow title={`${leadRef(l.id)} · ${l.need}`} meta={meta(l)} status={LEAD_STATUS_LABEL[l.status] ?? l.status}
              actions={
                <Button tone="outline" aria-expanded={open === l.id} onClick={() => setOpen(open === l.id ? null : l.id)}>
                  {open === l.id ? "Ocultar" : l.consent ? "Ver oportunidad" : "Ver resumen"}
                </Button>
              } />
            {open === l.id && (
              <div className="record-detail">
                <KeyValues rows={[
                  ["Necesidad", l.need],
                  ["Motivo", l.reason || "—"],
                  ["Presupuesto", l.budget || "—"],
                  ["Contacto", l.consent ? l.contact || "—" : "No autorizado · resumen anónimo"],
                  ["Registrada", dateTime(l.created_at)],
                ]} />
                {l.booking_id && (
                  <div style={{ marginTop: "var(--s12)" }}>
                    <Button tone="secondary" onClick={() => navigate(`/reservas/${l.booking_id}`)}>Ver reserva</Button>
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
        <p className="caption">Mostrando {plural(rows.length, "registro")}</p>
      </section>
    </>
  );
}

import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { RUN_STATUS_LABEL, TRANSFER_STATUS_LABEL, plural, routeText, runRef, shortDay, shortLocal, transferReqRef } from "../../../controllers/format";
import type { TransferRequest, TransferRun } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, EmptyState, ErrorBanner, KeyValues, Loading, RecordRow } from "../../components/Display";
import { PageHeader } from "../../components/Layout";
import { useTransfers } from "./useTransfers";

export function runStatusText(r: TransferRun) {
  if (r.needs_review) return "Revisar cambio de vuelo";
  if (r.status === "draft") return "Borrador · sin confirmar";
  return RUN_STATUS_LABEL[r.status] ?? r.status;
}

export function runMeta(r: TransferRun) {
  const time = shortLocal(r.departure_text).split(" · ")[1] ?? "—";
  const arr = shortLocal(r.arrival_text).split(" · ")[1] ?? "—";
  return `Salida ${time} · llegada prevista ${arr} · ${r.occupied}/${r.capacity} plazas · ${plural(r.requests.length, "reserva")}`;
}

export function requestMeta(q: TransferRequest) {
  return [plural(q.passengers, "pasajero"), q.booking, `vuelo ${q.flight}`, q.flight_unverified ? "vuelo no verificado" : q.flight_time_text ? `vuelo ${shortLocal(q.flight_time_text)}` : null]
    .filter(Boolean).join(" · ");
}

// S18 · Traslados (recepción: solo lectura)
export default function Transfers() {
  const navigate = useNavigate();
  const [open, setOpen] = useState<number | null>(null);
  const { data, error, loading } = useTransfers();
  const runs = data?.[0].runs ?? [];
  const loose = (data?.[1] ?? []).filter((q) => !q.run_id && q.status !== "cancelled");

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Traslados · Recepción" subtitle="Vista completa de solicitudes, vuelos y combis · Solo lectura" />
      <Banner title="Horarios confirmados en Mendoza (UTC−3)">Recepción consulta toda la programación. Administración confirma y modifica las salidas.</Banner>
      <ErrorBanner error={error} />
      <section className="records" aria-labelledby="registros">
        <h2 className="section-title" id="registros">Registros · {runs.length + loose.length}</h2>
        {loading && !data && <Loading />}
        {!loading && runs.length + loose.length === 0 && <EmptyState title="Sin traslados" body="Cuando un huésped pida traslado al reservar, aparece acá." />}
        {runs.map((r) => (
          <RecordRow key={`r${r.id}`} title={`${runRef(r.id)} · ${routeText(r.direction, r.airport)} · ${shortDay(r.service_date)}`}
            meta={runMeta(r)} status={runStatusText(r)}
            actions={<Button tone="outline" onClick={() => navigate(`/traslados/salidas/${r.id}`)}>{r.status === "confirmed" ? "Ver salida" : "Ver detalle"}</Button>} />
        ))}
        {loose.map((q) => (
          <div key={`q${q.id}`} className="record-group">
            <RecordRow title={`${transferReqRef(q.id)} · ${q.guest} · ${routeText(q.direction)}`} meta={`${requestMeta(q)} · por asignar`}
              status={`${TRANSFER_STATUS_LABEL[q.status] ?? q.status} · combi no confirmada`}
              actions={<Button tone="outline" aria-expanded={open === q.id} onClick={() => setOpen(open === q.id ? null : q.id)}>{open === q.id ? "Ocultar" : "Ver solicitud"}</Button>} />
            {open === q.id && (
              <div className="record-detail">
                <KeyValues rows={[
                  ["Fecha", shortDay(q.service_date)],
                  ["Vuelo", `${q.flight}${q.flight_status ? ` · ${q.flight_status}` : ""}`],
                  ["Fuente del vuelo", q.flight_unverified ? "No verificado · revisión manual" : `${q.flight_source ?? "—"} · consulta ${shortLocal(q.flight_checked_text)}`],
                  ["Precio cotizado", q.price_text],
                ]} />
              </div>
            )}
          </div>
        ))}
        <p className="caption">Mostrando {plural(runs.length + loose.length, "registro")}</p>
      </section>
      <p className="caption">Cada vuelo muestra su fuente, última consulta y si quedó sin verificar.</p>
    </>
  );
}

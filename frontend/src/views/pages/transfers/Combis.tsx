import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../../controllers/api";
import { plural, routeText, runRef, shortDay, transferReqRef } from "../../../controllers/format";
import { useAction } from "../../../controllers/useResource";
import { Button } from "../../components/Button";
import { Banner, Card, EmptyState, ErrorBanner, Loading, RecordRow } from "../../components/Display";
import { SelectField, TextField } from "../../components/Field";
import { Checkbox } from "../../components/Controls";
import { PageHeader } from "../../components/Layout";
import { requestMeta, runMeta, runStatusText } from "./Transfers";
import { useTransfers } from "./useTransfers";

// S19 · Programación de combis (administración)
export default function Combis() {
  const navigate = useNavigate();
  const { data, error, loading, reload } = useTransfers();
  const [panel, setPanel] = useState<"group" | "offer" | null>(null);
  const [group, setGroup] = useState({ service_date: "", direction: "airport_to_hotel" });
  const [offer, setOffer] = useState({ on: "", direction: "airport_to_hotel", enabled: false, reason: "" });
  const [notice, setNotice] = useState<string | null>(null);
  const [moveTarget, setMoveTarget] = useState<Record<number, string>>({});

  const runs = data?.[0].runs ?? [];
  const requests = data?.[1] ?? [];
  const loose = requests.filter((q) => !q.run_id && q.status === "requested");
  const dates = [...new Set(loose.map((q) => `${q.service_date}|${q.direction}`))];

  const act = useAction(async (fn: () => Promise<unknown>, msg: string) => {
    await fn();
    setNotice(msg);
    await reload();
  });

  return (
    <>
      <PageHeader eyebrow="Administración / Hotel Soteo" title="Programación de combis" subtitle="Administración · propuestas, cupos y revisión de vuelos" />
      <Banner title="La hora confirmada se conserva">Un cambio de vuelo genera una propuesta para revisión. Solo una confirmación administrativa envía un nuevo horario.</Banner>
      {notice && <Banner tone="ok" title={notice} />}
      <ErrorBanner error={error ?? act.error} />
      <section className="records" aria-labelledby="registros">
        <h2 className="section-title" id="registros">Registros · {runs.length + loose.length}</h2>
        {loading && !data && <Loading />}
        {!loading && runs.length + loose.length === 0 && <EmptyState title="Sin solicitudes de traslado" />}
        {runs.map((r) => (
          <RecordRow key={r.id} title={`${runRef(r.id)} · ${r.status === "draft" ? "Propuesta" : runStatusText(r)} · ${routeText(r.direction, r.airport)}`}
            meta={`${shortDay(r.service_date)} · ${runMeta(r)}`} status={r.needs_review ? "Revisión requerida" : runStatusText(r)}
            actions={
              r.needs_review ? <Button tone="outline" onClick={() => navigate(`/combis/${r.id}/reprogramar`)}>Reprogramar</Button>
                : <Button tone="outline" onClick={() => navigate(`/combis/${r.id}`)}>{r.status === "draft" ? "Revisar propuesta" : "Ver salida"}</Button>
            } />
        ))}
        {loose.map((q) => {
          const targets = runs.filter((r) => r.service_date === q.service_date && r.direction === q.direction && r.occupied + q.passengers <= r.capacity && ["draft", "confirmed"].includes(r.status));
          return (
            <RecordRow key={`q${q.id}`} title={`${transferReqRef(q.id)} · Sin asignar · ${q.guest}`} meta={`${shortDay(q.service_date)} · ${requestMeta(q)}`}
              status={q.flight_unverified ? "No confirmar automáticamente" : "Por agrupar"}
              actions={targets.length ? (
                <div className="btn-row">
                  <select className="field__control" aria-label={`Salida para ${transferReqRef(q.id)}`} value={moveTarget[q.id] ?? ""}
                    onChange={(e) => setMoveTarget({ ...moveTarget, [q.id]: e.target.value })} style={{ width: 140 }}>
                    <option value="">Mover a…</option>
                    {targets.map((r) => <option key={r.id} value={r.id}>{runRef(r.id)}</option>)}
                  </select>
                  <Button tone="outline" disabled={!moveTarget[q.id]}
                    onClick={() => void act.run(() => api.post(`/v1/admin/transfers/requests/${q.id}/move`, { target_run_id: Number(moveTarget[q.id]) }), `${transferReqRef(q.id)} movida.`)}>
                    Mover
                  </Button>
                </div>
              ) : undefined} />
          );
        })}
        <p className="caption">Mostrando {plural(runs.length + loose.length, "registro")}</p>
      </section>

      {panel === "group" && (
        <Card title="Agrupar solicitudes en salidas">
          <div className="form-grid">
            <SelectField label="Fecha y sentido con solicitudes sueltas" value={`${group.service_date}|${group.direction}`}
              onChange={(e) => { const [service_date, direction] = e.target.value.split("|"); setGroup({ service_date, direction }); }}>
              <option value="|airport_to_hotel">Elegí…</option>
              {dates.map((d) => { const [day, dir] = d.split("|"); return <option key={d} value={d}>{shortDay(day)} · {routeText(dir)}</option>; })}
            </SelectField>
          </div>
          <p className="caption" style={{ margin: "var(--s12) 0" }}>El sistema agrupa por horario de vuelo y capacidad. Las salidas quedan en borrador hasta que las confirmes.</p>
          <Button busy={act.busy} disabled={!group.service_date}
            onClick={() => void act.run(() => api.post("/v1/admin/transfers/propose-runs", group), "Propuesta creada. Revisala y confirmala.").then(() => setPanel(null))}>
            Proponer salidas
          </Button>
        </Card>
      )}
      {panel === "offer" && (
        <Card title="Disponibilidad por fecha">
          <div className="form-grid">
            <TextField label="Fecha" type="date" value={offer.on} onChange={(e) => setOffer({ ...offer, on: e.target.value })} />
            <SelectField label="Sentido" value={offer.direction} onChange={(e) => setOffer({ ...offer, direction: e.target.value })}>
              <option value="airport_to_hotel">Aeropuerto → hotel</option>
              <option value="hotel_to_airport">Hotel → aeropuerto</option>
            </SelectField>
            <TextField label="Motivo" value={offer.reason} onChange={(e) => setOffer({ ...offer, reason: e.target.value })} help="Queda registrado con tu usuario" />
          </div>
          <div style={{ margin: "var(--s12) 0" }}>
            <Checkbox label="Ofrecer traslado ese día" checked={offer.enabled} onChange={(v) => setOffer({ ...offer, enabled: v })} />
          </div>
          <Button busy={act.busy} disabled={!offer.on || !offer.reason.trim()}
            onClick={() => void act.run(() => api.put(`/v1/admin/services/transfer/date-overrides/${offer.on}`, { direction: offer.direction, enabled: offer.enabled, reason: offer.reason.trim() }),
              `Traslado ${offer.enabled ? "habilitado" : "deshabilitado"} para ${shortDay(offer.on)}. Las reservas nuevas lo respetan.`).then(() => setPanel(null))}>
            Guardar disponibilidad
          </Button>
        </Card>
      )}
      <div className="btn-row btn-row--stack">
        <Button onClick={() => setPanel(panel === "group" ? null : "group")}>Agrupar solicitudes</Button>
        <Button tone="secondary" onClick={() => setPanel(panel === "offer" ? null : "offer")}>Disponibilidad por fecha</Button>
        <Button tone="secondary" busy={act.busy} onClick={() => void act.run(() => api.post("/v1/admin/transfers/refresh-flights"), "Vuelos actualizados.")}>Actualizar vuelos</Button>
      </div>
      <p className="caption">Cada vuelo muestra su fuente, última consulta y si quedó sin verificar.</p>
    </>
  );
}

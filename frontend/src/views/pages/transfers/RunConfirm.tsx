import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../../../controllers/api";
import { plural, routeText, runRef, shortLocal } from "../../../controllers/format";
import { useAction, useResource } from "../../../controllers/useResource";
import type { StaffRow } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, Card, ErrorBanner, Loading, RecordRow } from "../../components/Display";
import { SelectField, TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";
import { requestMeta, runStatusText } from "./Transfers";
import { useRun } from "./useTransfers";

// S20 · Salida (confirmar propuesta)
export default function RunConfirm() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { run: r, offer, error, loading, data, reload } = useRun(id);
  const drivers = useResource(() => api.get<StaffRow[]>("/v1/admin/staff?role=transport"), []);
  const [f, setF] = useState({ vehicle: "", driver_user_id: "", departure_local: "" });
  const [result, setResult] = useState<string | null>(null);
  useEffect(() => {
    if (r) setF((x) => ({ vehicle: x.vehicle || r.vehicle || "", driver_user_id: x.driver_user_id || (r.driver_user_id ? String(r.driver_user_id) : ""), departure_local: x.departure_local || r.departure_local || "" }));
  }, [r]);
  const act = useAction(async () => {
    const driver = drivers.data?.find((d) => String(d.id) === f.driver_user_id);
    const res = await api.post<{ emails: unknown }>(`/v1/admin/transfers/runs/${id}/confirm`, {
      vehicle: f.vehicle.trim(), driver: driver?.name ?? "", driver_user_id: driver?.id ?? null, departure_local: f.departure_local || null,
    });
    setResult(res.emails === "already_sent" ? "Ya estaba confirmada: no se reenviaron correos." : "Salida confirmada. Se envió un aviso por reserva.");
    await reload();
  });

  if (loading && !data) return <Loading />;
  if (!r) return <ErrorBanner error={error ?? { message: "Salida inexistente." }} />;
  const unverified = r.requests.some((q) => q.flight_unverified);
  const draft = r.status === "draft";
  const travel = offer?.travel_minutes ?? 35;

  return (
    <>
      <PageHeader eyebrow="Administración / Hotel Soteo" title={`Salida ${runRef(r.id)}`} subtitle={`${routeText(r.direction, r.airport)} · ${shortLocal(r.departure_text).split(" · ")[0]}`} />
      {result ? <Banner tone="ok" title={result} /> : (
        <Banner title={draft ? "Revisá todos los vuelos y márgenes" : runStatusText(r)}>
          {draft ? "No se puede superar la capacidad ni confirmar un vuelo no verificado automáticamente." : "La salida ya está confirmada. Para cambiar el horario, reprogramala."}
        </Banner>
      )}
      <Card title="Datos a verificar">
        <div className="form-grid">
          <TextField label="Vehículo y capacidad" placeholder={`Combi 02 · ${r.capacity} plazas`} value={f.vehicle} onChange={(e) => setF({ ...f, vehicle: e.target.value })}
            help={`Ocupación propuesta: ${plural(r.occupied, "pasajero")} de ${r.capacity}`} disabled={!draft} />
          <SelectField label="Chofer" value={f.driver_user_id} onChange={(e) => setF({ ...f, driver_user_id: e.target.value })} help="Necesario para confirmar" disabled={!draft}>
            <option value="">Elegí…</option>
            {(drivers.data ?? []).filter((d) => d.active).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </SelectField>
          <TextField label="Recogida confirmada" type="datetime-local" value={f.departure_local} onChange={(e) => setF({ ...f, departure_local: e.target.value })}
            help={`Hora de Mendoza · encuentro en ${r.terminal ? `terminal ${r.terminal}` : "la terminal"} de ${r.airport}`} disabled={!draft} />
          <TextField label="Llegada prevista" value={shortLocal(r.arrival_text)} readOnly help={`Recorrido estimado: ${travel} minutos`} />
          <TextField label="Estado de los vuelos" value={unverified ? "Hay vuelos sin verificar" : "Vuelos verificados"} readOnly help="Fuente y última consulta en cada pasajero" />
          <TextField label="Notificación" value="Confirmar y enviar correo" readOnly help="Una comunicación por reserva y versión" />
        </div>
      </Card>
      <section className="records" aria-label="Pasajeros">
        <h2 className="section-title">Pasajeros · {r.occupied}</h2>
        {r.requests.map((q) => <RecordRow key={q.id} title={`${q.booking} · ${q.guest}`} meta={requestMeta(q)} status={q.flight_unverified ? "Vuelo no verificado" : undefined} />)}
      </section>
      <ErrorBanner error={act.error} />
      <div className="btn-row btn-row--stack">
        {draft && <Button busy={act.busy} disabled={!f.vehicle.trim() || !f.driver_user_id || unverified || r.occupied > r.capacity} onClick={() => void act.run()}>Confirmar y avisar</Button>}
        {r.status === "confirmed" && <Button tone="secondary" onClick={() => navigate(`/combis/${r.id}/reprogramar`)}>Reprogramar y avisar</Button>}
        <Button tone="secondary" onClick={() => navigate("/combis")}>Volver</Button>
      </div>
    </>
  );
}

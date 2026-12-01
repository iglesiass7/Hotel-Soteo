import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../../../controllers/api";
import { runRef, shortLocal } from "../../../controllers/format";
import { useAction } from "../../../controllers/useResource";
import { Button } from "../../components/Button";
import { Banner, Card, ErrorBanner, Loading } from "../../components/Display";
import { TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";
import { useRun } from "./useTransfers";

// S33 · Reprogramar salida
export default function RunReschedule() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { run: r, error, loading, data, reload } = useRun(id);
  const [when, setWhen] = useState("");
  const [done, setDone] = useState<string | null>(null);
  const act = useAction(async (kind: "reschedule" | "keep") => {
    if (kind === "reschedule") await api.post(`/v1/admin/transfers/runs/${id}/reschedule`, { new_departure_local: when });
    else await api.post(`/v1/admin/transfers/runs/${id}/keep`, { notify: true });
    setDone(kind === "reschedule" ? "Horario reprogramado. Cada reserva recibe el horario anterior y el nuevo." : "Se mantiene el horario. Se avisó que sigue vigente.");
    await reload();
  });

  if (loading && !data) return <Loading />;
  if (!r) return <ErrorBanner error={error ?? { message: "Salida inexistente." }} />;
  const current = shortLocal(r.departure_text);

  return (
    <>
      <PageHeader eyebrow="Administración / Hotel Soteo" title={`Reprogramar ${runRef(r.id)}`} subtitle={`Administración · ${r.needs_review ? "cambio de vuelo que requiere revisión" : "cambio de horario"}`} />
      {done ? <Banner tone="ok" title={done} /> : (
        <Banner title={`La hora vigente sigue siendo ${current} · UTC−3`}>La propuesta no modifica el horario comunicado hasta que confirmes la reprogramación.</Banner>
      )}
      <Card title="Datos a verificar">
        <div className="form-grid">
          <TextField label="Horario anterior" value={current} readOnly help="Confirmado y comunicado al huésped" />
          <TextField label="Nuevo horario propuesto" type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} help="Validá el margen aeroportuario de todos los pasajeros" disabled={r.status !== "confirmed"} />
          <TextField label="Motivo" value={r.review_reason ?? "Cambio solicitado por administración"} readOnly help="Fuente: última actualización de vuelos" />
          <TextField label="Notificación" value="Enviar horario anterior y nuevo" readOnly help="Correo por reserva y versión; sin duplicados" />
        </div>
      </Card>
      <ErrorBanner error={act.error} />
      <div className="btn-row btn-row--stack">
        <Button busy={act.busy} disabled={!when || r.status !== "confirmed"} onClick={() => void act.run("reschedule")}>Guardar y avisar</Button>
        <Button tone="secondary" disabled={r.status !== "confirmed"} onClick={() => void act.run("keep")}>Mantener horario</Button>
        <Button tone="secondary" onClick={() => navigate("/combis")}>Volver</Button>
      </div>
    </>
  );
}

import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../../controllers/api";
import { ROLE_LABEL } from "../../../controllers/format";
import { useMe } from "../../../controllers/session";
import { useAction } from "../../../controllers/useResource";
import type { RoomRequest } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, Card, ErrorBanner } from "../../components/Display";
import { SelectField, TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";

// S34 · Crear tarea global (administración y encargados)
export default function GlobalTask() {
  const me = useMe();
  const navigate = useNavigate();
  const [f, setF] = useState({ description: "", priority: "normal" });
  const [created, setCreated] = useState<RoomRequest | null>(null);
  const act = useAction(() => api.post<RoomRequest>("/v1/staff/global-tasks", { description: f.description.trim(), priority: f.priority }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await act.run();
    if (r) { setCreated(r); setF({ description: "", priority: "normal" }); }
  }

  return (
    <>
      <PageHeader eyebrow={`${ROLE_LABEL[me.role]} / Hotel Soteo`} title="Crear tarea global" subtitle="Solicitud excepcional para todo el personal" />
      {created && (
        <Banner tone="ok" title={`Tarea ${created.reference} creada`}>Se avisó a todo el personal activo según sus preferencias. Una sola persona puede tomarla.</Banner>
      )}
      <form onSubmit={submit} className="stack">
        <Card title="Datos a verificar">
          <div className="form-grid">
            <TextField label="Descripción" placeholder="Preparar el salón principal" required value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} help="Explicá una acción concreta" />
            <TextField label="Alcance" value="Global · todos los equipos autorizados" readOnly help="La crea un responsable; el agente no" />
            <SelectField label="Prioridad" value={f.priority} onChange={(e) => setF({ ...f, priority: e.target.value })} help="Urgente suena distinto en los avisos">
              <option value="normal">Normal</option>
              <option value="medium">Media</option>
              <option value="urgent">Urgente</option>
            </SelectField>
          </div>
        </Card>
        <ErrorBanner error={act.error} />
        <div className="btn-row btn-row--stack">
          <Button type="submit" busy={act.busy} disabled={f.description.trim().length < 5}>Crear tarea global</Button>
          {created && <Button tone="secondary" type="button" onClick={() => navigate(`/tareas/${created.id}`)}>Ver tarea</Button>}
        </div>
        <p className="caption">La tarea se muestra a todos los autorizados. Los avisos respetan la preferencia de cada usuario y solo una persona puede tomarla.</p>
      </form>
    </>
  );
}

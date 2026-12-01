import { useState } from "react";
import { api } from "../../../controllers/api";
import { ROLE_LABEL, TEAM_LABEL, floorsText, plural } from "../../../controllers/format";
import { useMe } from "../../../controllers/session";
import { useAction, useResource } from "../../../controllers/useResource";
import type { FloorInfo, StaffRow } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, ErrorBanner, KeyValues, Loading, RecordRow } from "../../components/Display";
import { Toggle } from "../../components/Controls";
import { PageHeader } from "../../components/Layout";

const ROLE_SCOPE: Record<string, string> = {
  admin: "Todo el panel · configuración, combis y personal",
  reception: "Reservas, estadías, objetos y traslados en lectura",
  kitchen: "Preparación de todos los pisos · sin selector de pisos",
  housekeeping: "Tareas de limpieza de los pisos que cubre",
  room_service: "Entregas de pedidos preparados de los pisos que cubre",
  maintenance: "Averías de los pisos que cubre",
  transport: "Solo sus viajes confirmados",
};

// S25 · Personal y permisos
export default function Staff() {
  const me = useMe();
  const { data, error, loading, reload } = useResource(
    () => Promise.all([api.get<StaffRow[]>("/v1/admin/staff"), api.get<FloorInfo[]>("/v1/staff/floors")]), []);
  const [open, setOpen] = useState<number | null>(null);
  const act = useAction(async (u: StaffRow, active: boolean) => {
    await api.patch(`/v1/admin/staff/${u.id}`, { active });
    await reload();
  });
  const [rows, floors] = data ?? [[], []];
  const nums = (ids: number[]) => floors.filter((f) => ids.includes(f.id)).map((f) => f.number);

  function meta(u: StaffRow) {
    const floorPart = ["housekeeping", "room_service", "maintenance"].includes(u.role) ? floorsText(nums(u.floor_ids), u.all_floors) : null;
    return [floorPart && floorPart.charAt(0).toUpperCase() + floorPart.slice(1), ROLE_SCOPE[u.role]?.split(" · ")[0],
      `avisos ${u.notifications_enabled ? "activados" : "desactivados"}`].filter(Boolean).join(" · ");
  }

  return (
    <>
      <PageHeader eyebrow="Administración / Hotel Soteo" title="Personal y permisos" subtitle="Administración · usuarios, equipos y roles fijos" />
      <Banner title="Permisos aplicados por el backend">El usuario no cambia su propio rol. No se registran jornadas ni horas de trabajo.</Banner>
      <ErrorBanner error={error ?? act.error} />
      <section className="records" aria-labelledby="registros">
        <h2 className="section-title" id="registros">Registros · {rows.length}</h2>
        {loading && !data && <Loading />}
        {rows.map((u) => (
          <div key={u.id} className="record-group">
            <RecordRow title={`${u.name.split(" (")[0]} · ${ROLE_LABEL[u.role] ?? u.role}`} meta={meta(u)}
              status={u.active ? "Usuario activo" : "Usuario desactivado"}
              actions={<Button tone="outline" aria-expanded={open === u.id} onClick={() => setOpen(open === u.id ? null : u.id)}>{open === u.id ? "Ocultar" : "Ver permisos"}</Button>} />
            {open === u.id && (
              <div className="record-detail">
                <KeyValues rows={[
                  ["Usuario", u.username],
                  ["Rol y equipo", `${ROLE_LABEL[u.role] ?? u.role} · ${TEAM_LABEL[u.team] ?? u.team}`],
                  ["Alcance", ROLE_SCOPE[u.role] ?? "—"],
                  ["Encargado de", u.supervised_teams.length ? u.supervised_teams.map((t) => TEAM_LABEL[t] ?? t).join(", ") : "—"],
                ]} />
                <div style={{ marginTop: "var(--s12)" }}>
                  <Toggle checked={u.active} labelOn="Activo" labelOff="Desactivado" ariaLabel={`Acceso de ${u.username}`}
                    disabled={act.busy || u.id === me.id} onChange={(v) => void act.run(u, v)} />
                  {u.id === me.id && <p className="caption" style={{ marginTop: "var(--s8)" }}>No podés desactivar tu propia cuenta.</p>}
                </div>
              </div>
            )}
          </div>
        ))}
        <p className="caption">Mostrando {plural(rows.length, "registro")}</p>
      </section>
    </>
  );
}

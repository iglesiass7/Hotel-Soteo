import { useEffect, useState } from "react";
import { api, ApiError } from "../../../controllers/api";
import { ROLE_LABEL } from "../../../controllers/format";
import { useSession, useMe } from "../../../controllers/session";
import { useAction, useResource } from "../../../controllers/useResource";
import type { FloorInfo, Me } from "../../../models/types";
import { Button } from "../../components/Button";
import { Checkbox, Toggle } from "../../components/Controls";
import { Banner, Card, ErrorBanner, Loading } from "../../components/Display";
import { PageHeader } from "../../components/Layout";

// S17 · Mis preferencias (avisos y pisos que atiende)
export default function Preferences() {
  const me = useMe();
  const { setMe } = useSession();
  const floorsRes = useResource(() => api.get<FloorInfo[]>("/v1/staff/floors"), []);
  const [all, setAll] = useState(me.all_floors);
  const [selected, setSelected] = useState<number[]>(me.floor_ids);
  const [saved, setSaved] = useState<string | null>(null);
  useEffect(() => { setAll(me.all_floors); setSelected(me.floor_ids); }, [me.all_floors, me.floor_ids]);

  const notif = useAction(async (enabled: boolean) => {
    const r = await api.patch<Me>("/v1/staff/me/notification-preferences", { notifications_enabled: enabled });
    setMe({ ...me, ...r });
    setSaved(enabled ? "Avisos activados. Los avisos viejos se marcaron como leídos." : "Avisos desactivados. Podés seguir consultando tus tareas.");
  });
  const floors = useAction(async () => {
    const r = await api.put<Me>("/v1/staff/me/floor-coverage", { all_floors: all, floor_ids: all ? [] : selected });
    setMe({ ...me, ...r });
    setSaved("Cobertura de pisos guardada.");
  });

  const blocked = floors.error instanceof ApiError && floors.error.code === "active_tasks_on_removed_floor"
    ? ((floors.error.data as { tasks?: string[] } | null)?.tasks ?? []) : null;
  const toggleFloor = (id: number, on: boolean) => setSelected(on ? [...selected, id] : selected.filter((x) => x !== id));
  const dirty = all !== me.all_floors || [...selected].sort().join() !== [...me.floor_ids].sort().join();

  return (
    <>
      <PageHeader eyebrow={`${ROLE_LABEL[me.role]} / Hotel Soteo`} title="Mis preferencias" subtitle="Configuración personal de cobertura y avisos." />
      {saved && <Banner tone="ok" title={saved} />}
      {me.uses_floor_selector && (
        <Banner title="Cobertura de pisos">Si quitás un piso con una tarea activa, primero debés finalizarla o devolverla a la cola.</Banner>
      )}
      <Card title="Notificaciones">
        <p className="field__label" style={{ marginBottom: "var(--s8)" }}>Avisos {me.notifications_enabled ? "activados" : "desactivados"}</p>
        <Toggle checked={me.notifications_enabled} onChange={(v) => void notif.run(v)} disabled={notif.busy} ariaLabel="Avisos del equipo" />
        <p className="caption" style={{ marginTop: "var(--s12)" }}>Recibí nuevos avisos y sonidos de tu equipo. Al desactivar, podés seguir consultando tareas.</p>
        <ErrorBanner error={notif.error} />
      </Card>
      <Card title="Pisos que atendés">
        {!me.uses_floor_selector ? (
          <p className="caption">Tu rol ({ROLE_LABEL[me.role]}) no usa selector de pisos: ves las tareas de tu equipo en todo el hotel.</p>
        ) : floorsRes.loading && !floorsRes.data ? <Loading /> : (
          <div className="stack" style={{ gap: "var(--s12)" }}>
            <p className="caption">Rol: {ROLE_LABEL[me.role]} · el rol lo asigna administración</p>
            {(floorsRes.data ?? []).map((f) => (
              <Checkbox key={f.id} label={`${f.label} · ${!all && selected.includes(f.id) ? "seleccionado" : "sin seleccionar"}`}
                checked={!all && selected.includes(f.id)} disabled={all} onChange={(v) => toggleFloor(f.id, v)} />
            ))}
            <Checkbox label={`Todos los pisos · ${all ? "seleccionado" : "sin seleccionar"}`} checked={all} onChange={setAll} />
            <p className="caption">Sin pisos seleccionados, no verás tareas de piso. Recepción, cocina y transporte no usan este selector.</p>
          </div>
        )}
      </Card>
      {blocked && (
        <Banner title="No se puede quitar ese piso todavía">Tenés tareas activas ahí: {blocked.join(", ")}. Finalizalas o devolvelas a la cola.</Banner>
      )}
      {!blocked && <ErrorBanner error={floors.error} />}
      {me.uses_floor_selector && (
        <div className="btn-row btn-row--stack">
          <Button busy={floors.busy} disabled={!dirty} onClick={() => void floors.run()}>Guardar cambios</Button>
        </div>
      )}
    </>
  );
}

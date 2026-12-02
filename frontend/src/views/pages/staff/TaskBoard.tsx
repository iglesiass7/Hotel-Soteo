import { useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { REQUEST_STATUS_LABEL, TEAM_LABEL, floorsText, itemsText, plural, time } from "../../../controllers/format";
import { useMe } from "../../../controllers/session";
import type { Me, RoomRequest } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, ErrorBanner, Loading, TaskCard } from "../../components/Display";
import { PageHeader } from "../../components/Layout";
import { claimedBy, floorNumber, useTasks } from "./useTasks";

const RECENT_MIN = 180; // listas o completadas en las últimas 3 horas

function boardTitle(me: Me) {
  switch (me.role) {
    case "kitchen": return { eyebrow: "Cocina / Hotel Soteo", title: "Cocina" };
    case "room_service": return { eyebrow: "Room service / Hotel Soteo", title: "Entregas · Room service" };
    case "maintenance": return { eyebrow: "Mantenimiento / Hotel Soteo", title: "Mis tareas · Mantenimiento" };
    case "housekeeping": return { eyebrow: "Limpieza / Hotel Soteo", title: me.supervised_teams.length ? "Tareas del equipo" : "Mis tareas · Limpieza" };
    default: return { eyebrow: "Operación / Hotel Soteo", title: "Tareas del equipo" };
  }
}

function statusLine(r: RoomRequest) {
  if (r.priority === "urgent" && r.status === "pending") return `Urgente · ${r.reference}`;
  if (r.change_status === "pending") return `Cambio pendiente · ${r.reference}`;
  if (r.follow_up_count > 0 && r.status !== "completed") return `Seguimiento · ${r.reference}`;
  if (r.status === "in_progress") return `${r.type === "food" ? "En preparación" : r.type === "food_delivery" ? "En reparto" : "En proceso"} · ${r.reference}`;
  return `${REQUEST_STATUS_LABEL[r.status] ?? r.status} · ${r.reference}`;
}

// S13 Limpieza · S15 Cocina · S16 Room service · S35 Mantenimiento (mismo tablero, distinto equipo)
export default function TaskBoard() {
  const me = useMe();
  const navigate = useNavigate();
  const { data, error, loading } = useTasks();
  const [tasks, floors] = data ?? [[], []];

  const cols = useMemo(() => {
    // Tercera columna: llamados repetidos, revisiones y lo listo/completado en las últimas 3 horas.
    const follow = (r: RoomRequest) =>
      (r.follow_up_count > 0 && ["pending", "in_progress"].includes(r.status)) ||
      r.status === "ready" || r.status === "needs_review" ||
      (r.status === "completed" && r.minutes_since_progress < RECENT_MIN);
    const rank = (r: RoomRequest) => (r.priority === "urgent" ? 0 : r.priority === "medium" ? 1 : 2);
    const byRank = (a: RoomRequest, b: RoomRequest) => rank(a) - rank(b) || a.created_at.localeCompare(b.created_at);
    return {
      pending: tasks.filter((r) => r.status === "pending" && !follow(r)).sort(byRank),
      progress: tasks.filter((r) => r.status === "in_progress" && !follow(r)).sort(byRank),
      follow: tasks.filter(follow).slice(0, 8),
    };
  }, [tasks]);

  const urgent = tasks.find((r) => r.priority === "urgent" && r.status === "pending");
  const called = tasks.find((r) => r.follow_up_count > 0 && ["pending", "in_progress"].includes(r.status));
  const myFloors = floors.filter((f) => me.floor_ids.includes(f.id)).map((f) => f.number);
  const coverage = me.uses_floor_selector ? `Cobertura: ${floorsText(myFloors, me.all_floors)}` : "Sin filtro de pisos";
  const { eyebrow, title } = boardTitle(me);
  const subtitle = me.role === "kitchen" ? "Preparación de comida · sin filtro de pisos"
    : `${coverage}${me.role === "room_service" ? " · Solo pedidos preparados" : ""} · Avisos ${me.notifications_enabled ? "activados" : "desactivados"}`;

  function card(r: RoomRequest) {
    const floor = floorNumber(floors, r.floor_id);
    const where = [r.room && `Hab. ${r.room}`, floor && `Piso ${floor}`, r.type === "food" && (r.included_in_plan ? `${r.meal ?? "comida"} incluida · sin cargo` : r.total_text)].filter(Boolean).join(" · ");
    const who = r.assigned_to === me.id ? "Asignada a vos" : r.assigned_to ? `Tomada por ${claimedBy(r) ?? "otra persona"}` : "Sin asignar";
    const detail =
      r.follow_up_count > 0 && r.status !== "completed" ? `${plural(r.follow_up_count, "llamado")} · Aviso al encargado`
        : r.change_status === "pending" ? `${time(r.created_at)} · Cambio solicitado`
          : r.status === "ready" ? "Preparación finalizada · entrega vinculada creada"
            : r.status === "completed" ? "Completada"
              : r.eta_minutes && r.status === "in_progress" ? `Estimación del equipo: ${r.eta_minutes} min`
                : `${time(r.created_at)} · ${who}${r.priority_reason && r.priority !== "normal" ? ` · ${r.priority_reason}` : ""}`;
    return (
      <TaskCard key={r.id} status={statusLine(r)} title={r.description || itemsText(r.items)}
        meta={`${where}${where ? " · " : ""}${TEAM_LABEL[r.team] ?? r.team}`} detail={detail}
        action={<Button block onClick={() => navigate(`/tareas/${r.id}`)}>Ver tarea</Button>} />
    );
  }

  return (
    <>
      <PageHeader eyebrow={eyebrow} title={title} subtitle={subtitle} />
      {me.role === "kitchen" ? (
        <Banner title="Preparar no equivale a entregar">Al marcar listo, el sistema crea una tarea de entrega para room service del piso.</Banner>
      ) : urgent ? (
        <Banner title={`Urgencia · ${urgent.reference}${urgent.room ? ` · Habitación ${urgent.room}` : ""}`}>
          {urgent.description}. El aviso llega al equipo que cubre el piso; no a recepción por defecto.
        </Banner>
      ) : called ? (
        <Banner title={`El huésped volvió a llamar · ${called.reference}`}>El seguimiento conserva el pedido original. No cambia automáticamente su prioridad.</Banner>
      ) : null}
      {me.uses_floor_selector && !me.all_floors && me.floor_ids.length === 0 && (
        <Banner title="No elegiste pisos">Sin pisos seleccionados no vas a ver tareas de habitación. Elegilos en Mis preferencias.</Banner>
      )}
      <ErrorBanner error={error} />
      {loading && !data ? <Loading /> : (
        <div className="task-board">
          {([["Pendientes", cols.pending], ["En proceso", cols.progress], ["Seguimiento / listas", cols.follow]] as const).map(([label, list]) => (
            <section key={label} className="task-board__col" aria-label={label}>
              <h2 className="task-board__title">{label}</h2>
              {list.length ? list.map(card) : <p className="task-board__empty">Nada por ahora.</p>}
            </section>
          ))}
        </div>
      )}
      <div className="btn-row btn-row--stack">
        <Button onClick={() => navigate("/preferencias")}>Mis preferencias</Button>
      </div>
    </>
  );
}

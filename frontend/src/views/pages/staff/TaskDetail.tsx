import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../../../controllers/api";
import { PRIORITY_LABEL, REQUEST_STATUS_LABEL, TEAM_LABEL, itemsText, plural, time } from "../../../controllers/format";
import { useMe } from "../../../controllers/session";
import { useAction } from "../../../controllers/useResource";
import type { RoomRequest } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, Card, ErrorBanner, InfoGrid, Loading, Timeline, historyItems } from "../../components/Display";
import { SelectField, TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";
import { claimedBy, floorNumber, useTasks } from "./useTasks";

function eyebrowFor(team: string) {
  return `${TEAM_LABEL[team] ?? "Operación"} / Hotel Soteo`;
}

function titleFor(r: RoomRequest) {
  if (r.type === "food") return `Preparación ${r.reference}`;
  if (r.type === "food_delivery") return `Entrega ${r.reference}`;
  if (r.priority === "urgent" && r.status === "pending") return `Tarea urgente ${r.reference}`;
  return r.status === "pending" ? `Tarea ${r.reference} · Pendiente` : `Tarea ${r.reference}`;
}

// S14 · S30 · S31 · S36 · S37 — una tarea; las acciones dependen del estado y del rol.
export default function TaskDetail() {
  const { id } = useParams();
  const me = useMe();
  const navigate = useNavigate();
  const { data, error, loading, reload } = useTasks();
  const [reason, setReason] = useState("");
  const [eta, setEta] = useState("");
  const [prio, setPrio] = useState({ priority: "", reason: "" });
  const [notice, setNotice] = useState<string | null>(null);
  const act = useAction(async (path: string, body?: unknown, msg?: string) => {
    const r = await api.post<RoomRequest>(`/v1/staff/room-requests/${id}/${path}`, body);
    setNotice(msg ?? null);
    await reload();
    return r;
  });

  const [tasks, floors] = data ?? [[], []];
  const r = tasks.find((t) => String(t.id) === id);
  if (loading && !data) return <Loading />;
  if (!r) {
    return (
      <>
        <ErrorBanner error={error ?? { message: "No encontramos esa tarea o ya no la podés ver con tu cobertura de pisos." }} />
        <div className="btn-row"><Button tone="secondary" onClick={() => navigate(-1)}>Volver</Button></div>
      </>
    );
  }

  const floor = floorNumber(floors, r.floor_id);
  const mine = r.assigned_to === me.id;
  const supervisor = me.role === "admin" || me.supervised_teams.includes(r.team);
  const canWork = r.status === "in_progress" && (mine || supervisor);
  const changePending = r.change_status === "pending";
  const assigned = mine ? "asignada a vos" : r.assigned_to ? `tomada por ${claimedBy(r) ?? "otra persona"}` : "sin asignar";
  const change = r.pending_change;
  const changeText = change?.cancel ? `Cancelar el pedido${change.reason ? ` · ${change.reason}` : ""}`
    : change?.items ? `${itemsText(r.items)} → ${itemsText(change.items)}` : "—";
  const subtitle = [r.room && `Hab. ${r.room}`, floor && `Piso ${floor}`, TEAM_LABEL[r.team], assigned].filter(Boolean).join(" · ");
  const doneLabel = r.type === "food" ? "Marcar listo" : r.type === "food_delivery" ? "Confirmar entrega" : "Finalizar";
  const doneMsg = r.type === "food" ? "Pedido listo. Se creó la tarea de entrega para room service." : r.type === "food_delivery" ? "Entrega confirmada." : "Tarea finalizada.";

  const info = [
    { label: "Estado", value: `${REQUEST_STATUS_LABEL[r.status] ?? r.status} · versión ${r.version}` },
    { label: "Prioridad / motivo", value: `${PRIORITY_LABEL[r.priority] ?? r.priority}${r.priority_reason ? ` · ${r.priority_reason}` : ""}` },
    { label: r.items?.length ? "Ítems" : "Solicitud", value: r.items?.length ? itemsText(r.items) : r.description },
    r.included_in_plan
      ? { label: "Cobro", value: `Sin cargo · ${r.meal ?? "comida"} incluida en la reserva` }
      : r.total_text ? { label: "Total registrado", value: `${r.total_text}${r.meal ? ` · ${r.meal}` : ""} · cobro por definir` } : null,
    changePending ? { label: "Cambio", value: changeText } : null,
    r.follow_up_count ? { label: "Seguimientos", value: `${plural(r.follow_up_count, "llamado adicional", "llamados adicionales")}${r.last_follow_up_reason ? ` · «${r.last_follow_up_reason}»` : ""}` } : null,
    r.eta_minutes ? { label: "Estimación del personal", value: `${r.eta_minutes} minutos · información orientativa` } : null,
    { label: "Equipo destinatario", value: `${TEAM_LABEL[r.team] ?? r.team}${floor ? ` · piso ${floor}` : ""}` },
  ].filter(Boolean) as { label: string; value: string }[];

  return (
    <>
      <PageHeader eyebrow={eyebrowFor(r.team)} title={titleFor(r)} subtitle={subtitle} />
      {notice && <Banner tone="ok" title={notice} />}
      {changePending ? (
        <Banner title="Cambio pendiente de aceptación">{changeText}. Resolvé el cambio antes de finalizar.</Banner>
      ) : r.status === "pending" && r.priority === "urgent" ? (
        <Banner title="Atención prioritaria">La urgencia se comunica con texto y destaque visual, además del sonido cuando los avisos están activados.</Banner>
      ) : r.status === "pending" ? (
        <Banner title="Asignación exclusiva">Si otra persona la toma primero, la vista se actualiza y muestra quién la tiene.</Banner>
      ) : r.status === "ready" ? (
        <Banner tone="ok" title="Preparación finalizada">Room service tiene la tarea de entrega vinculada. El pedido todavía no está entregado.</Banner>
      ) : null}

      <Card title="Información de la operación"><InfoGrid items={info} /></Card>

      {canWork && changePending && (
        <Card title="Resolución del cambio">
          <TextField label="Motivo de rechazo" placeholder="Escribí un motivo si no se puede aplicar" value={reason} onChange={(e) => setReason(e.target.value)} help="Obligatorio al rechazar" />
          <div className="btn-row btn-row--stack" style={{ marginTop: "var(--s16)" }}>
            <Button busy={act.busy} onClick={() => void act.run("resolve-change", { accept: true }, "Cambio aceptado.")}>Aceptar cambio</Button>
            <Button tone="secondary" disabled={!reason.trim()} onClick={() => void act.run("resolve-change", { accept: false, reason: reason.trim() }, "Cambio rechazado.")}>No se puede aplicar</Button>
          </div>
        </Card>
      )}

      {canWork && r.type === "food" && (
        <Card title="Datos a verificar">
          <div className="form-grid">
            <TextField label="Tiempo estimado (minutos)" type="number" min={1} max={240} placeholder={r.eta_minutes ? String(r.eta_minutes) : "15"}
              value={eta} onChange={(e) => setEta(e.target.value)} help="Solo el personal puede cargar una estimación" />
          </div>
          <div className="btn-row" style={{ marginTop: "var(--s12)" }}>
            <Button tone="secondary" disabled={!eta || Number(eta) < 1} onClick={() => void act.run("eta", { minutes: Number(eta) }, "Estimación guardada.").then(() => setEta(""))}>Guardar estimación</Button>
          </div>
        </Card>
      )}

      {supervisor && ["pending", "in_progress"].includes(r.status) && (
        <Card title="Prioridad · encargado">
          <div className="form-grid">
            <SelectField label="Nueva prioridad" value={prio.priority} onChange={(e) => setPrio({ ...prio, priority: e.target.value })}>
              <option value="">Elegí…</option>
              <option value="urgent">Urgente</option>
              <option value="medium">Media</option>
              <option value="normal">Normal</option>
            </SelectField>
            <TextField label="Motivo" value={prio.reason} onChange={(e) => setPrio({ ...prio, reason: e.target.value })} help="Queda en el historial" />
          </div>
          <div className="btn-row" style={{ marginTop: "var(--s12)" }}>
            <Button tone="secondary" disabled={!prio.priority || !prio.reason.trim()}
              onClick={() => void act.run("priority", { priority: prio.priority, reason: prio.reason.trim() }, "Prioridad actualizada.").then(() => setPrio({ priority: "", reason: "" }))}>
              Cambiar prioridad
            </Button>
          </div>
        </Card>
      )}

      <Card title="Historial"><Timeline items={historyItems([...(r.history ?? [])].reverse())} /></Card>
      <ErrorBanner error={act.error} />

      <div className="btn-row btn-row--stack">
        {r.status === "pending" && <Button busy={act.busy} onClick={() => void act.run("claim", undefined, "Tarea tomada. Ahora es tuya.")}>Tomar tarea</Button>}
        {canWork && <Button busy={act.busy} disabled={changePending} onClick={() => void act.run("complete", undefined, doneMsg)}>{doneLabel}</Button>}
        {canWork && <Button tone="secondary" onClick={() => void act.run("release", undefined, "Tarea devuelta a la cola.")}>Devolver tarea</Button>}
        <Button tone="secondary" onClick={() => navigate(-1)}>Volver</Button>
      </div>
      <p className="caption">
        {changePending ? "Finalizar está bloqueado mientras haya un cambio pendiente. Rechazar requiere un motivo."
          : r.type === "food" ? "Al marcar listo, el sistema genera la entrega vinculada. El pedido todavía no está entregado."
            : r.type === "food_delivery" ? "Solo la persona asignada o un encargado puede finalizar."
              : `Creada ${time(r.created_at)}. Solo la persona asignada o un encargado puede finalizar.`}
      </p>
    </>
  );
}

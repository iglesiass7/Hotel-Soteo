// Presentación de datos del backend: fechas en hora de Mendoza, montos y etiquetas en español.
import type { NotificationItem, Role } from "../models/types";

const TZ = "America/Argentina/Mendoza";

function parseDay(iso: string): Date {
  // Fechas de estadía (YYYY-MM-DD) son locales: se fijan al mediodía para no correrse de día.
  return iso.length === 10 ? new Date(`${iso}T12:00:00-03:00`) : new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`);
}

export function longDate(iso?: string): string {
  const d = iso ? parseDay(iso) : new Date();
  const s = new Intl.DateTimeFormat("es-AR", { timeZone: TZ, weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(d);
  return s.charAt(0).toUpperCase() + s.slice(1).replace(",", "");
}

// Chrome formatea es-AR como "01-dic"; armamos "1 dic" / "1 de diciembre" a mano para que sea igual en todos lados.
function dayMonthParts(iso: string, month: "short" | "long") {
  const parts = new Intl.DateTimeFormat("es-AR", { timeZone: TZ, day: "numeric", month }).formatToParts(parseDay(iso));
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  return { day: get("day"), month: get("month").replace(".", "") };
}

export function shortDay(iso: string): string {
  const { day, month } = dayMonthParts(iso, "short");
  return `${day} ${month}`;
}

export function dayMonth(iso: string): string {
  const { day, month } = dayMonthParts(iso, "long");
  return `${day} de ${month}`;
}

export function dayRange(from: string, to: string): string {
  const a = parseDay(from);
  const b = parseDay(to);
  const fmt = (d: Date, o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("es-AR", { timeZone: TZ, ...o }).format(d);
  const sameMonth = fmt(a, { month: "short" }) === fmt(b, { month: "short" });
  return sameMonth
    ? `${fmt(a, { day: "2-digit" })}–${fmt(b, { day: "2-digit" })} ${dayMonthParts(to, "short").month}`
    : `${shortDay(from)} – ${shortDay(to)}`;
}

export function time(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("es-AR", { timeZone: TZ, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(parseDay(iso));
}

export function dateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("es-AR", { timeZone: TZ, day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(parseDay(iso));
}

export function money(cents: number | null | undefined): string {
  if (cents === null || cents === undefined) return "—";
  return new Intl.NumberFormat("es-AR", { style: "currency", currency: "ARS", maximumFractionDigits: 0 }).format(cents / 100);
}

export function pad2(n: number): string {
  return String(n).padStart(2, "0");
}

export function guestsText(n: number): string {
  return `${n} ${n === 1 ? "huésped" : "huéspedes"}`;
}

export const ROLE_LABEL: Record<Role, string> = {
  admin: "Administración",
  reception: "Recepción",
  kitchen: "Cocina",
  housekeeping: "Limpieza",
  room_service: "Room service",
  maintenance: "Mantenimiento",
  transport: "Transporte",
};

export const TEAM_LABEL: Record<string, string> = {
  housekeeping: "Limpieza",
  maintenance: "Mantenimiento",
  kitchen: "Cocina",
  room_service: "Room service",
  reception: "Recepción",
  transport: "Transporte",
  admin: "Administración",
  all: "Todo el personal",
};

export const PRIORITY_LABEL: Record<string, string> = {
  urgent: "Urgente",
  critical: "Crítica",
  high: "Alta",
  medium: "Media",
  normal: "Normal",
};

export const REQUEST_STATUS_LABEL: Record<string, string> = {
  pending: "Pendiente",
  in_progress: "En proceso",
  ready: "Lista para entregar",
  completed: "Completada",
  cancelled: "Cancelada",
};

export const REQUEST_TYPE_LABEL: Record<string, string> = {
  food: "Pedido de comida",
  towels: "Toallas y batas",
  amenities: "Amenities",
  housekeeping: "Limpieza de habitación",
  maintenance: "Avería",
  delivery: "Entrega",
  review: "Revisión",
  global: "Tarea global",
};

export function bookingStatusText(status: string, stay: string | null, payment?: string): string {
  if (status === "pending_demo_payment") return "Pre-reserva · pago pendiente";
  if (status === "expired") return "Vencida";
  if (status === "cancelled") return "Cancelada";
  const pay = payment?.startsWith("simulado") ? "pago simulado" : "sin pago";
  if (stay === "checked_in") return `Alojada · ${pay}`;
  if (stay === "checked_out") return `Salida registrada · ${pay}`;
  return `Esperada · ${pay}`;
}

export const LOST_STATUS_LABEL: Record<string, string> = {
  searching: "En búsqueda",
  manual_review: "Revisión manual",
  matched: "Coincidencia encontrada",
  awaiting_pickup: "Listo para retirar",
  delivered: "Entregado",
  closed: "Cerrado",
};

export const FOUND_STATUS_LABEL: Record<string, string> = {
  unclaimed: "En custodia · sin reclamo",
  in_custody: "En custodia",
  matched: "Vinculado a reclamo",
  delivered: "Entregado",
};

export const RUN_STATUS_LABEL: Record<string, string> = {
  draft: "Propuesta",
  confirmed: "Confirmada",
  en_route: "En viaje",
  completed: "Completada",
  cancelled: "Cancelada",
};

export const TRANSFER_STATUS_LABEL: Record<string, string> = {
  requested: "Solicitado",
  assigned: "Asignado a salida",
  confirmed: "Confirmado",
  completed: "Completado",
  cancelled: "Cancelado",
};

export function directionText(d: string): string {
  return d === "airport_to_hotel" ? "Aeropuerto → hotel" : "Hotel → aeropuerto";
}

export const EMAIL_STATUS_LABEL: Record<string, string> = {
  queued: "En cola",
  sent: "Aceptado por el proveedor",
  console: "Modo demo · no salió",
  failed: "Falló",
  delayed: "Demorado · Resend reintenta",
  delivered: "Entregado al servidor del destinatario",
  bounced: "Rebotó",
  complained: "Marcado como spam",
  suppressed: "Suprimido por Resend",
};

export const EMAIL_KIND_LABEL: Record<string, string> = {
  payment_link: "Enlace de pago",
  lost_item: "Aviso de reclamo",
  transfer_cancelled: "Traslado cancelado",
  transfer_confirmed: "Traslado confirmado",
  booking_confirmed: "Reserva confirmada",
  claimant_code: "Código de verificación",
  pickup_code: "Código de retiro",
  transfer_schedule: "Horario de traslado",
  transfer_rescheduled: "Traslado reprogramado",
  transfer_updated: "Traslado reprogramado",
  transfer_still_valid: "Traslado · horario vigente",
};

const NOTIF_LABEL: Record<string, string> = {
  new_request: "Nueva solicitud",
  follow_up: "El huésped volvió a llamar",
  follow_up_escalation: "Seguimiento escalado al encargado",
  follow_up_reassign: "Seguimiento para reasignar",
  change_requested: "El huésped pidió un cambio",
  cancel_requested: "El huésped pidió cancelar",
  request_changed: "Solicitud modificada",
  request_cancelled: "Solicitud cancelada",
  request_released: "Tarea liberada",
  review_requested: "Revisión solicitada",
  delivery_ready: "Pedido listo para entregar",
  disputed_delivery: "Entrega en disputa",
  global_task: "Nueva tarea global",
  booking_confirmed: "Reserva confirmada",
  found_item_registered: "Objeto registrado",
  lost_item_review: "Reclamo para revisión manual",
  lost_item_urgent: "Reclamo urgente",
  pickup_pending: "Retiro pendiente",
  upgrade_interest: "Interés en mejora de categoría",
};

export function notificationLabel(n: NotificationItem): string {
  const base = NOTIF_LABEL[n.type] ?? n.type;
  const ref = n.resource.includes(":") ? n.resource.split(":")[1] : n.resource;
  return `${base} · ${ref}`;
}

const HISTORY_LABEL: Record<string, string> = {
  created: "Solicitud registrada",
  claimed: "Tarea tomada",
  released: "Tarea devuelta",
  ready: "Preparación lista",
  completed: "Completada",
  eta_set: "Tiempo estimado informado",
  priority_changed: "Prioridad cambiada",
  guest_follow_up: "El huésped volvió a llamar",
  amend_requested: "Cambio solicitado",
  cancel_requested: "Cancelación solicitada",
  change_accepted: "Cambio aceptado",
  change_rejected: "Cambio rechazado",
};

export function historyLabel(event: string): string {
  return HISTORY_LABEL[event] ?? event;
}

export function actorText(actor?: string, name?: string): string {
  if (name) return name.split(" (")[0];
  if (!actor) return "Sistema";
  if (actor.startsWith("agent") || actor.startsWith("guest")) return "Agente de habitación";
  if (actor.startsWith("staff")) return "Personal";
  if (actor.startsWith("system")) return "Sistema";
  return actor;
}

/** "1 registro", "3 registros". Si el plural no es regular, se pasa explícito. */
export function plural(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** Referencias internas legibles: HE-007 (hallazgo), OC-021 (oportunidad). */
export function itemRef(id: number): string {
  return `HE-${String(id).padStart(3, "0")}`;
}

export function leadRef(id: number): string {
  return `OC-${String(id).padStart(3, "0")}`;
}

export function capitalize(s: string | null | undefined): string {
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : "";
}

/** "Celular · Samsung · negro" a partir de los campos estructurados. */
export function itemText(x: { category: string; brand?: string | null; color?: string | null }): string {
  return [capitalize(x.category), capitalize(x.brand), x.color].filter(Boolean).join(" · ");
}

export const LEAD_STATUS_LABEL: Record<string, string> = {
  new: "Resumen anónimo",
  pending_followup: "Pendiente de seguimiento",
  contacted: "Contactado",
  closed: "Cerrado",
};

export function itemsText(items: { name: string; quantity: number }[] | null | undefined): string {
  return (items ?? []).map((i) => `${i.quantity} × ${i.name}`).join(" · ");
}

/** "pisos 1 y 3", "piso 2", "todos los pisos". */
export function floorsText(numbers: number[], all: boolean): string {
  if (all) return "todos los pisos";
  if (!numbers.length) return "sin pisos";
  const sorted = [...numbers].sort((a, b) => a - b);
  if (sorted.length === 1) return `piso ${sorted[0]}`;
  return `pisos ${sorted.slice(0, -1).join(", ")} y ${sorted[sorted.length - 1]}`;
}

export function runRef(id: number): string {
  return `TR-${String(id).padStart(3, "0")}`;
}

export function transferReqRef(id: number): string {
  return `TS-${String(id).padStart(3, "0")}`;
}

/** "Aeropuerto MDZ → Hotel" según la dirección del traslado. */
export function routeText(direction: string, airport = "MDZ"): string {
  return direction === "airport_to_hotel" ? `Aeropuerto ${airport} → Hotel` : `Hotel → Aeropuerto ${airport}`;
}

/** "06/12/2026 10:30 (hora de Mendoza)" → "06/12 · 10:30". */
export function shortLocal(text: string | null | undefined): string {
  if (!text) return "—";
  const m = text.match(/^(\d{2})\/(\d{2})\/\d{4} (\d{2}:\d{2})/);
  return m ? `${m[1]}/${m[2]} · ${m[3]}` : text;
}

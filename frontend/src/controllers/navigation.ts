import type { Me, Role } from "../models/types";

// Menús por rol (Figma · NAVEGACIÓN · Menús por rol). La UI no concede permisos: el backend filtra cada consulta.
export interface NavItem {
  label: string;
  to: string;
}

const RECEPTION: NavItem[] = [
  { label: "Hoy", to: "/hoy" },
  { label: "Reservas", to: "/reservas" },
  { label: "Hallazgos", to: "/hallazgos" },
  { label: "Reclamos", to: "/reclamos" },
  { label: "Oportunidades", to: "/oportunidades" },
  { label: "Traslados", to: "/traslados" },
  { label: "Correos", to: "/correos" },
];

const ADMIN: NavItem[] = [
  { label: "Combis", to: "/combis" },
  { label: "Menú", to: "/menu" },
  { label: "Servicios", to: "/servicios" },
  { label: "Habitaciones", to: "/habitaciones" },
  { label: "Personal", to: "/personal" },
  { label: "Tarea global", to: "/tarea-global" },
];

const MENUS: Record<Role, NavItem[]> = {
  reception: RECEPTION,
  admin: ADMIN,
  housekeeping: [
    { label: "Mis tareas", to: "/tareas" },
    { label: "Preferencias", to: "/preferencias" },
  ],
  maintenance: [
    { label: "Mis tareas", to: "/tareas" },
    { label: "Preferencias", to: "/preferencias" },
  ],
  kitchen: [
    { label: "Cocina", to: "/cocina" },
    { label: "Menú", to: "/menu" },
    { label: "Preferencias", to: "/preferencias" },
  ],
  room_service: [
    { label: "Entregas", to: "/entregas" },
    { label: "Preferencias", to: "/preferencias" },
  ],
  transport: [
    { label: "Mis viajes", to: "/viajes" },
    { label: "Preferencias", to: "/preferencias" },
  ],
};

export function navFor(me: Me): NavItem[] {
  const items = [...MENUS[me.role]];
  // Encargados (supervisan equipos) pueden crear tareas globales.
  if (me.role !== "admin" && me.supervised_teams.length && !items.some((i) => i.to === "/tarea-global")) {
    items.splice(items.length - 1, 0, { label: "Tarea global", to: "/tarea-global" });
  }
  // La administración también ve la operación de recepción.
  if (me.role === "admin") items.push(...RECEPTION.filter((r) => !items.some((i) => i.to === r.to)));
  return items;
}

export function homeFor(role: Role): string {
  return MENUS[role][0].to;
}

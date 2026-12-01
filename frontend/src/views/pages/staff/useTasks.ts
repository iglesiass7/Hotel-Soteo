import { api } from "../../../controllers/api";
import { useNotifications } from "../../../controllers/notifications";
import { useResource } from "../../../controllers/useResource";
import type { FloorInfo, RoomRequest } from "../../../models/types";

/** Tareas visibles para quien está logueado (el backend filtra por equipo y pisos) + pisos para mostrar números. */
export function useTasks() {
  const { tick } = useNotifications();
  return useResource(
    () => Promise.all([
      api.get<RoomRequest[]>("/v1/staff/room-requests?include_closed=true"),
      api.get<FloorInfo[]>("/v1/staff/floors"),
    ]),
    [tick],
    20000,
  );
}

export function floorNumber(floors: FloorInfo[], id: number | null): number | null {
  return floors.find((f) => f.id === id)?.number ?? null;
}

export function claimedBy(r: RoomRequest): string | null {
  const last = [...(r.history ?? [])].reverse().find((h) => h.event === "claimed");
  return last?.name?.split(" (")[0] ?? null;
}

import { api } from "../../../controllers/api";
import { useResource } from "../../../controllers/useResource";
import type { TransferRequest, TransferRun } from "../../../models/types";

export interface RunsResponse {
  offer: { vehicle_capacity: number; travel_minutes: number } & Record<string, unknown>;
  runs: TransferRun[];
}

/** Salidas + solicitudes. El backend decide qué ve cada rol (el chofer solo sus salidas confirmadas). */
export function useTransfers(withRequests = true) {
  return useResource(
    () => Promise.all([
      api.get<RunsResponse>("/v1/staff/transfers/runs"),
      withRequests ? api.get<TransferRequest[]>("/v1/staff/transfers/requests") : Promise.resolve([] as TransferRequest[]),
    ]),
    [withRequests],
    30000,
  );
}

export function useRun(id: string | undefined) {
  const res = useTransfers(false);
  const run = res.data?.[0].runs.find((r) => String(r.id) === id) ?? null;
  return { ...res, run, offer: res.data?.[0].offer };
}

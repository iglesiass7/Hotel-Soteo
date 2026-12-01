import { useState } from "react";
import { api } from "../../../controllers/api";
import { RUN_STATUS_LABEL, plural, routeText, runRef, shortLocal } from "../../../controllers/format";
import { useAction } from "../../../controllers/useResource";
import { Button } from "../../components/Button";
import { Banner, Card, EmptyState, ErrorBanner, InfoGrid, Loading, RecordRow } from "../../components/Display";
import { PageHeader } from "../../components/Layout";
import { useTransfers } from "./useTransfers";

// S21 · Mis viajes (transporte): solo salidas confirmadas asignadas a este usuario.
export default function MyTrips() {
  const { data, error, loading, reload } = useTransfers(false);
  const [notice, setNotice] = useState<string | null>(null);
  const runs = data?.[0].runs ?? [];
  const act = useAction(async (runId: number, status: string) => {
    await api.post(`/v1/staff/transfers/runs/${runId}/mark`, { status });
    setNotice(status === "en_route" ? "Viaje marcado en camino." : "Viaje finalizado.");
    await reload();
  });

  return (
    <>
      <PageHeader eyebrow="Transporte / Hotel Soteo" title="Mis viajes" subtitle="Transporte · Solo salidas asignadas a tu usuario" />
      {notice && <Banner tone="ok" title={notice} />}
      <ErrorBanner error={error ?? act.error} />
      {loading && !data && <Loading />}
      {!loading && runs.length === 0 && <EmptyState title="No tenés viajes asignados" body="Cuando administración confirme una salida con tu usuario, aparece acá." />}
      {runs.map((r) => (
        <div key={r.id} className="stack">
          <Card title={`${runRef(r.id)} · ${(RUN_STATUS_LABEL[r.status] ?? r.status).toLowerCase()}`}>
            <InfoGrid items={[
              { label: "Dirección", value: routeText(r.direction, r.airport) },
              { label: "Recogida", value: `${shortLocal(r.departure_text)} · UTC−3` },
              { label: "Llegada prevista", value: `${shortLocal(r.arrival_text)} · UTC−3` },
              { label: "Vehículo / pasajeros", value: `${r.vehicle ?? "—"} · ${r.occupied} de ${r.capacity} plazas` },
              { label: "Encuentro", value: `${r.terminal ? `Terminal ${r.terminal}` : "Terminal"} · aeropuerto ${r.airport} · punto acordado` },
            ]} />
          </Card>
          <section className="records" aria-label={`Pasajeros de ${runRef(r.id)}`}>
            <h2 className="section-title">Pasajeros</h2>
            {r.requests.map((q) => (
              <RecordRow key={q.id} title={`${q.booking} · ${q.guest}`} meta={`${plural(q.passengers, "pasajero")} · vuelo ${q.flight}${q.flight_time_text ? ` · ${shortLocal(q.flight_time_text)}` : ""}`} />
            ))}
          </section>
          <div className="btn-row btn-row--stack">
            {r.status === "confirmed" && <Button busy={act.busy} onClick={() => void act.run(r.id, "en_route")}>Marcar en camino</Button>}
            {r.status === "en_route" && <Button busy={act.busy} onClick={() => void act.run(r.id, "completed")}>Finalizar viaje</Button>}
          </div>
        </div>
      ))}
    </>
  );
}

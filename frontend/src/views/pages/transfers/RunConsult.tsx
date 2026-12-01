import { useNavigate, useParams } from "react-router-dom";
import { plural, routeText, runRef, shortLocal } from "../../../controllers/format";
import { Button } from "../../components/Button";
import { Banner, Card, ErrorBanner, InfoGrid, Loading, RecordRow } from "../../components/Display";
import { PageHeader } from "../../components/Layout";
import { requestMeta, runStatusText } from "./Transfers";
import { useRun } from "./useTransfers";

// S29 · Salida en modo consulta (recepción)
export default function RunConsult() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { run: r, error, loading, data } = useRun(id);
  if (loading && !data) return <Loading />;
  if (!r) return <ErrorBanner error={error ?? { message: "Salida inexistente." }} />;
  const sources = [...new Set(r.requests.map((q) => (q.flight_unverified ? "no verificado" : q.flight_source)).filter(Boolean))].join(" · ");
  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title={`Salida ${runRef(r.id)} · Consulta`} subtitle="Recepción · programación en modo de lectura" />
      <Banner title={`${runStatusText(r)} · solo lectura`}>Para modificar el horario o la oferta, solicitá revisión a administración.</Banner>
      <Card title="Información de la operación">
        <InfoGrid items={[
          { label: "Dirección", value: routeText(r.direction, r.airport) },
          { label: "Recogida / llegada prevista", value: `${shortLocal(r.departure_text)} / ${shortLocal(r.arrival_text).split(" · ")[1] ?? "—"} · UTC−3` },
          { label: "Vehículo y chofer", value: r.vehicle ? `${r.vehicle} · ${r.driver}` : "A confirmar" },
          { label: "Pasajeros", value: `${r.occupied} de ${r.capacity} plazas · ${plural(r.requests.length, "reserva")}` },
          { label: "Vuelo / fuente", value: sources || "—" },
          { label: "Versión del horario", value: `v${r.schedule_version}${r.review_reason ? ` · ${r.review_reason}` : ""}` },
        ]} />
      </Card>
      <section className="records" aria-label="Pasajeros">
        <h2 className="section-title">Pasajeros</h2>
        {r.requests.map((q) => <RecordRow key={q.id} title={`${q.booking} · ${q.guest}`} meta={requestMeta(q)} />)}
      </section>
      <div className="btn-row btn-row--stack"><Button onClick={() => navigate("/traslados")}>Ver traslados</Button></div>
    </>
  );
}

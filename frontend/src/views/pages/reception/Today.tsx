import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../../controllers/api";
import { bookingStatusText, dayRange, guestsText, longDate, pad2, plural } from "../../../controllers/format";
import { useNotifications } from "../../../controllers/notifications";
import { useResource } from "../../../controllers/useResource";
import type { BookingView, TodayBoard } from "../../../models/types";
import { Button } from "../../components/Button";
import { Segmented } from "../../components/Controls";
import { Banner, EmptyState, ErrorBanner, Loading, MetricCard, RecordRow } from "../../components/Display";
import { PageHeader } from "../../components/Layout";

type Tab = "arrivals" | "in_house" | "departures";

// S02 · Recepción · Hoy
export default function Today() {
  const navigate = useNavigate();
  const { tick } = useNotifications();
  const { data, error, loading } = useResource(() => api.get<TodayBoard>("/v1/reception/today"), [tick], 30000);
  const [tab, setTab] = useState<Tab>("arrivals");

  const news = data ? data.pending_pickups.length + data.upgrade_interests.length + data.lost_item_reviews.length + data.unpaid_holds.length : 0;
  const rows: BookingView[] = data ? data[tab] : [];

  function actionFor(b: BookingView) {
    if (tab === "arrivals") return <Button tone="outline" onClick={() => navigate(`/reservas/${b.id}/check-in`)}>Registrar ingreso</Button>;
    if (tab === "departures") return <Button tone="outline" onClick={() => navigate(`/reservas/${b.id}/check-out`)}>Registrar salida</Button>;
    return <Button tone="outline" onClick={() => navigate(`/reservas/${b.id}`)}>Ver reserva</Button>;
  }

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Recepción · Hoy" subtitle={`${longDate(data?.date)} · Mendoza (UTC−3)`} />
      <ErrorBanner error={error} />
      {loading && !data && <Loading />}
      {data && (
        <>
          {news > 0 && (
            <Banner title={`${news} ${news === 1 ? "novedad" : "novedades"} para recepción`}>
              {[
                data.pending_pickups.length && plural(data.pending_pickups.length, "retiro pendiente", "retiros pendientes"),
                data.lost_item_reviews.length && `${plural(data.lost_item_reviews.length, "reclamo")} en revisión manual`,
                data.upgrade_interests.length && plural(data.upgrade_interests.length, "interés en mejorar categoría", "intereses en mejorar categoría"),
                data.unpaid_holds.length && plural(data.unpaid_holds.length, "pre-reserva sin pago", "pre-reservas sin pago"),
              ].filter(Boolean).join(" · ")}
              . Revisalo cuando puedas.
            </Banner>
          )}
          <div className="metrics">
            <MetricCard label="Llegadas" value={pad2(data.arrivals.length)} detail={plural(data.arrivals.length, "check-in pendiente", "check-ins pendientes")} />
            <MetricCard label="Alojados" value={pad2(data.in_house.length)} detail={plural(new Set(data.in_house.map((b) => b.room)).size, "habitación ocupada", "habitaciones ocupadas")} />
            <MetricCard label="Salidas" value={pad2(data.departures.length)} detail={plural(data.departures.length, "check-out pendiente", "check-outs pendientes")} />
            <MetricCard label="Retiros" value={pad2(data.pending_pickups.length)} detail="Identidad y código requeridos" />
          </div>
          <Segmented<Tab>
            label="Secciones del día"
            value={tab}
            onChange={setTab}
            options={[
              { value: "arrivals", label: `Llegadas · ${data.arrivals.length}` },
              { value: "in_house", label: `Alojados · ${data.in_house.length}` },
              { value: "departures", label: `Salidas · ${data.departures.length}` },
            ]}
          />
          <section className="records" aria-labelledby="actividad">
            <h2 className="section-title" id="actividad">Actividad de la estadía</h2>
            {rows.length === 0 ? (
              <EmptyState title="Sin movimientos" body="No hay registros para esta sección hoy." />
            ) : (
              rows.map((b) => (
                <RecordRow
                  key={b.id}
                  title={`${b.guest_name} · ${b.reference}`}
                  meta={`${b.room_type} · Hab. ${b.room} · ${guestsText(b.guests)} · ${dayRange(b.check_in, b.check_out)}`}
                  status={bookingStatusText(b.status, b.stay_status, b.payment)}
                  actions={actionFor(b)}
                />
              ))
            )}
            <p className="caption">Mostrando {plural(rows.length, "registro")}</p>
          </section>
          <div className="btn-row btn-row--stack">
            <Button onClick={() => navigate("/reservas")}>Buscar reserva</Button>
          </div>
        </>
      )}
    </>
  );
}

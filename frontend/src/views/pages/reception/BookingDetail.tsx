import { useNavigate, useParams } from "react-router-dom";
import { api } from "../../../controllers/api";
import { EMAIL_KIND_LABEL, EMAIL_STATUS_LABEL, bookingStatusText, dateTime, dayMonth, time } from "../../../controllers/format";
import { useResource } from "../../../controllers/useResource";
import type { BookingDetail as Detail } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, Card, ErrorBanner, InfoGrid, Loading, Timeline } from "../../components/Display";
import { PageHeader } from "../../components/Layout";

function nights(a: string, b: string) {
  return Math.round((new Date(b).getTime() - new Date(a).getTime()) / 86400000);
}

function stayLine(b: Detail) {
  const n = nights(b.check_in, b.check_out);
  return `${dayMonth(b.check_in)} al ${dayMonth(b.check_out)} · ${n} ${n === 1 ? "noche" : "noches"}`;
}

export function useBooking(id: string | undefined) {
  return useResource(() => api.get<Detail>(`/v1/reception/bookings/${id}`), [id]);
}

// S04 · Reserva (ficha)
export default function BookingDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { data: b, error, loading } = useBooking(id);

  if (loading && !b) return <Loading />;
  if (!b) return <ErrorBanner error={error} />;

  const paymentEmail = [...b.emails].reverse().find((e) => e.kind === "payment_link");
  const extras = [
    ...(b.extras?.extras ?? []).map((e) => `${e.name} (${e.persons} pers.)`),
    ...(b.extras?.transfers ?? []).map((t) => `Traslado ${t.flight_number} · falta confirmar combi`),
    b.extras?.bed ? `Camas: ${b.extras.bed.label}` : null,
  ].filter(Boolean);

  const history = [
    b.checked_out_at && { at: b.checked_out_at, title: "Check-out registrado", detail: "Recepción · acceso de habitación finalizado" },
    b.checked_in_at && { at: b.checked_in_at, title: "Check-in registrado", detail: "Recepción · PIN de habitación entregado" },
    b.demo_paid_at && { at: b.demo_paid_at, title: "Pago simulado registrado", detail: "Confirmado por el sistema · no es un cobro real" },
    ...b.emails.map((e) => e.sent_at && { at: e.sent_at, title: `Correo · ${EMAIL_KIND_LABEL[e.kind] ?? e.kind}`, detail: EMAIL_STATUS_LABEL[e.status] ?? e.status }),
    b.created_at && { at: b.created_at, title: "Pre-reserva creada", detail: "Cotización revalidada y habitación asignada" },
  ].filter(Boolean) as { at: string; title: string; detail: string }[];
  history.sort((x, y) => y.at.localeCompare(x.at));

  const paid = b.status === "confirmed_demo_paid";
  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title={`Reserva ${b.reference}`} subtitle={`${b.guest_name} · ${b.room_type} · Habitación ${b.room}`} />
      <Banner title={paid ? "Confirmada · pago de demostración" : bookingStatusText(b.status, b.stay_status, b.payment)}>
        {paid
          ? `La estadía figura como ${b.stay_status === "checked_in" ? "alojada" : b.stay_status === "checked_out" ? "finalizada" : "esperada"}. Un pago simulado no es un cobro real.`
          : b.hold_expires_at
            ? `La pre-reserva vence a las ${time(b.hold_expires_at)} si no se completa el pago de demostración.`
            : "Esta reserva no tiene un pago de demostración registrado."}
      </Banner>
      <Card title="Información de la operación">
        <InfoGrid items={[
          { label: "Estadía", value: stayLine(b) },
          { label: "Huéspedes", value: `${b.adults} ${b.adults === 1 ? "adulto" : "adultos"} · ${b.children} ${b.children === 1 ? "menor" : "menores"}` },
          { label: "Habitación / piso", value: `${b.room}${b.floor ? ` · Piso ${b.floor}` : ""}` },
          { label: "Importe", value: `${b.total_text} · impuestos incluidos` },
          { label: "Extras", value: extras.length ? extras.join(" · ") : "Sin extras" },
          { label: "Correo de pago", value: paymentEmail ? `${EMAIL_STATUS_LABEL[paymentEmail.status] ?? paymentEmail.status} · ${time(paymentEmail.sent_at)}` : "No enviado" },
          { label: "Contacto", value: `${b.email} · Doc. ${b.document_hint}` },
        ]} />
      </Card>
      <Card title="Historial">
        <Timeline items={history.map((h) => ({ title: `${dateTime(h.at)} · ${h.title}`, detail: h.detail }))} />
      </Card>
      <div className="btn-row btn-row--stack">
        {paid && b.stay_status === "expected" && <Button onClick={() => navigate(`/reservas/${b.id}/check-in`)}>Registrar ingreso</Button>}
        {b.stay_status === "checked_in" && <Button onClick={() => navigate(`/reservas/${b.id}/check-out`)}>Registrar salida</Button>}
        {(b.extras?.transfers?.length ?? 0) > 0 && <Button tone="secondary" onClick={() => navigate("/traslados")}>Ver traslado</Button>}
        <Button tone="secondary" onClick={() => navigate("/reservas")}>Volver a reservas</Button>
      </div>
    </>
  );
}

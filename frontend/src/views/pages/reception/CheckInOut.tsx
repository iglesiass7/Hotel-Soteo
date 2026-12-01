import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../../../controllers/api";
import { dateTime, longDate } from "../../../controllers/format";
import { useAction } from "../../../controllers/useResource";
import { Button } from "../../components/Button";
import { Checkbox } from "../../components/Controls";
import { Banner, Card, ErrorBanner, InfoGrid, Loading } from "../../components/Display";
import { PageHeader } from "../../components/Layout";
import { useBooking } from "./BookingDetail";

// S05 · Registrar check-in
export function CheckIn() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { data: b, error, loading } = useBooking(id);
  const [identity, setIdentity] = useState(false);
  const [pin, setPin] = useState<string | null>(null);
  const action = useAction(() => api.post<{ room_pin_once: string }>(`/v1/reception/bookings/${id}/check-in`));

  if (loading && !b) return <Loading />;
  if (!b) return <ErrorBanner error={error} />;
  const canCheckIn = b.status === "confirmed_demo_paid" && b.stay_status === "expected";

  async function confirm() {
    const r = await action.run();
    if (r) setPin(r.room_pin_once);
  }

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Registrar check-in" subtitle={`${b.reference} · ${b.guest_name} · Habitación ${b.room}`} />
      {pin ? (
        <Banner tone="ok" title="Ingreso registrado">
          <p>Entregá este PIN al huésped para usar el asistente de la habitación. <strong>No se vuelve a mostrar.</strong></p>
          <p className="pin" aria-label={`PIN ${pin.split("").join(" ")}`}>{pin}</p>
        </Banner>
      ) : (
        <Banner title={canCheckIn ? "Comprobá a la persona antes de ingresar" : "No se puede registrar el ingreso"}>
          {canCheckIn ? "La reserva debe estar confirmada y la estadía en estado esperada." : "Solo se hace check-in de una reserva confirmada que todavía no llegó."}
        </Banner>
      )}
      <Card title="Datos a verificar">
        <InfoGrid items={[
          { label: "Reserva", value: `${b.reference} · ${b.status === "confirmed_demo_paid" ? "confirmada" : "sin confirmar"}` },
          { label: "Habitación", value: `${b.room}${b.floor ? ` · Piso ${b.floor}` : ""}` },
          { label: "Documento registrado", value: b.document_hint },
          { label: "Estadía", value: `${longDate(b.check_in)} → ${longDate(b.check_out)}` },
        ]} />
        {!pin && canCheckIn && (
          <Checkbox label="Identidad comprobada en recepción con documento" checked={identity} onChange={setIdentity} />
        )}
      </Card>
      <ErrorBanner error={action.error} />
      <div className="btn-row btn-row--stack">
        {!pin && <Button onClick={() => void confirm()} disabled={!canCheckIn || !identity} busy={action.busy}>Confirmar ingreso</Button>}
        <Button tone="secondary" onClick={() => navigate(`/reservas/${b.id}`)}>Volver a reserva</Button>
      </div>
      <p className="muted" style={{ fontSize: 14 }}>La acción registra empleado y hora. Un segundo check-in no vuelve a aplicarse.</p>
    </>
  );
}

// S06 · Registrar check-out
export function CheckOut() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { data: b, error, loading, reload } = useBooking(id);
  const action = useAction(() => api.post(`/v1/reception/bookings/${id}/check-out`));
  const [done, setDone] = useState(false);

  if (loading && !b) return <Loading />;
  if (!b) return <ErrorBanner error={error} />;
  const canCheckOut = b.stay_status === "checked_in";

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Registrar check-out" subtitle={`${b.reference} · ${b.guest_name} · ${b.room_type}`} />
      {done ? (
        <Banner tone="ok" title="Salida registrada">El acceso de la habitación quedó finalizado.</Banner>
      ) : (
        <Banner title={canCheckOut ? "Confirmar salida de la estadía" : "No se puede registrar la salida"}>
          {canCheckOut ? "Esta acción finaliza el acceso de habitación y registra quién realizó el check-out." : "Solo se hace check-out de un huésped alojado."}
        </Banner>
      )}
      <Card title="Datos a verificar">
        <InfoGrid items={[
          { label: "Estadía actual", value: `${b.stay_status === "checked_in" ? "Alojada" : b.stay_status === "checked_out" ? "Finalizada" : "Esperada"} · Hab. ${b.room}` },
          { label: "Ingreso", value: dateTime(b.checked_in_at) },
          { label: "Salida prevista", value: `${longDate(b.check_out)} · hora local (UTC−3)` },
          { label: "Pago", value: `${b.payment} · el estado del pago se conserva` },
        ]} />
      </Card>
      <ErrorBanner error={action.error} />
      <div className="btn-row btn-row--stack">
        {!done && (
          <Button disabled={!canCheckOut} busy={action.busy}
            onClick={() => void action.run().then((r) => { if (r !== undefined) { setDone(true); void reload(); } })}>
            Confirmar salida
          </Button>
        )}
        <Button tone="secondary" onClick={() => navigate(-1)}>Volver</Button>
      </div>
    </>
  );
}

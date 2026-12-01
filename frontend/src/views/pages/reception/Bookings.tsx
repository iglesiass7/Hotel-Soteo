import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, qs } from "../../../controllers/api";
import { bookingStatusText, dayRange, plural } from "../../../controllers/format";
import { useResource } from "../../../controllers/useResource";
import type { BookingView } from "../../../models/types";
import { Button } from "../../components/Button";
import { EmptyState, ErrorBanner, Loading, RecordRow } from "../../components/Display";
import { SelectField, TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";

const FILTERS: Record<string, (b: BookingView) => boolean> = {
  all: () => true,
  pending: (b) => b.status === "pending_demo_payment",
  expected: (b) => b.status === "confirmed_demo_paid" && b.stay_status === "expected",
  checked_in: (b) => b.stay_status === "checked_in",
  checked_out: (b) => b.stay_status === "checked_out",
  expired: (b) => b.status === "expired" || b.status === "cancelled",
};

function statusFor(b: BookingView) {
  if (b.status === "expired") return "Vencida · cupo liberado";
  if (b.status === "pending_demo_payment") return "Pendiente de pago demo";
  return bookingStatusText(b.status, b.stay_status, b.payment);
}

// S03 · Reservas
export default function Bookings() {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const { data, error, loading } = useResource(() => api.get<BookingView[]>(`/v1/reception/bookings${qs({ q: query })}`), [query]);
  const rows = useMemo(() => (data ?? []).filter(FILTERS[filter]), [data, filter]);

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Reservas" subtitle="Buscá por referencia, nombre o documento. Datos ficticios de demostración." />
      <form className="search-bar" onSubmit={(e) => { e.preventDefault(); setQuery(text.trim()); }} role="search">
        <TextField label="Buscar reserva" placeholder="Referencia o nombre" value={text} onChange={(e) => setText(e.target.value)} help="Ejemplo: SOT-LLEGA1 o un documento completo" />
        <SelectField label="Estado de reserva" value={filter} onChange={(e) => setFilter(e.target.value)} help="Pago y estadía se filtran por separado">
          <option value="all">Todas</option>
          <option value="pending">Pendiente de pago</option>
          <option value="expected">Confirmada · esperada</option>
          <option value="checked_in">Alojada</option>
          <option value="checked_out">Salida registrada</option>
          <option value="expired">Vencida o cancelada</option>
        </SelectField>
        <div style={{ paddingTop: 32 }}>
          <Button type="submit">Buscar</Button>
        </div>
      </form>
      <ErrorBanner error={error} />
      <section className="records" aria-labelledby="registros">
        <h2 className="section-title" id="registros">Registros · {rows.length}</h2>
        {loading && <Loading />}
        {!loading && rows.length === 0 && (
          <EmptyState title="No hay resultados" body="Probá con otra referencia o cambiá los filtros."
            action={<Button tone="secondary" onClick={() => { setText(""); setQuery(""); setFilter("all"); }}>Limpiar filtros</Button>} />
        )}
        {rows.map((b) => (
          <RecordRow key={b.id} title={`${b.guest_name} · ${b.reference}`}
            meta={`${dayRange(b.check_in, b.check_out)} · ${b.room_type} · Hab. ${b.room} · ${b.total_text}`}
            status={statusFor(b)}
            actions={<Button tone="outline" onClick={() => navigate(`/reservas/${b.id}`)}>Ver detalle</Button>} />
        ))}
        <p className="caption">Mostrando {plural(rows.length, "registro")}</p>
      </section>
    </>
  );
}

import { api } from "../../../controllers/api";
import { plural } from "../../../controllers/format";
import { useResource } from "../../../controllers/useResource";
import type { FloorRooms } from "../../../models/types";
import { Banner, ErrorBanner, Loading, RecordRow } from "../../components/Display";
import { PageHeader } from "../../components/Layout";

// S24 · Habitaciones y pisos (fuente oficial; solo lectura en esta demo)
export default function Rooms() {
  const { data, error, loading } = useResource(() => api.get<FloorRooms[]>("/v1/admin/rooms"), [], 30000);
  const floors = data ?? [];
  const total = floors.reduce((n, f) => n + f.rooms.length, 0);
  const sample = floors.flatMap((f) => f.rooms.map((r) => ({ r, f }))).find(({ r, f }) => Math.floor(Number(r.number) / 100) !== f.number);

  return (
    <>
      <PageHeader eyebrow="Administración / Hotel Soteo" title="Habitaciones y pisos" subtitle="Administración · fuente oficial de categoría, capacidad y piso" />
      <Banner title="El piso nunca se deduce del número de habitación">
        {sample ? `${sample.r.number} pertenece al ${sample.f.label.toLowerCase()} en los datos de demostración. ` : ""}La cotización final depende de fechas y extras.
      </Banner>
      <ErrorBanner error={error} />
      {loading && !data && <Loading />}
      {floors.map((f) => (
        <section key={f.id} className="records" aria-label={f.label}>
          <h2 className="section-title">{f.label} · {plural(f.rooms.length, "habitación", "habitaciones")}</h2>
          {f.rooms.map((r) => (
            <RecordRow key={r.id} title={`${r.number} · ${r.type} · ${f.label}`}
              meta={[`Hasta ${plural(r.capacity, "persona")}`, r.beds.join(" o "), "wifi y baño privado", r.guest && `alojado: ${r.guest}`].filter(Boolean).join(" · ")}
              status={`${r.rate_text} / noche base · ${r.status}`} />
          ))}
        </section>
      ))}
      {!loading && <p className="caption">Mostrando {plural(total, "habitación", "habitaciones")} · para cambiar categorías o pisos se edita la base de datos.</p>}
    </>
  );
}

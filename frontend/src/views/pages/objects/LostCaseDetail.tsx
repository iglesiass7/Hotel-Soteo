import { useNavigate, useParams } from "react-router-dom";
import { api } from "../../../controllers/api";
import { LOST_STATUS_LABEL, PRIORITY_LABEL, capitalize, dateTime, dayRange, itemRef, itemText } from "../../../controllers/format";
import { useResource } from "../../../controllers/useResource";
import type { LostCaseDetail as Detail } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, Card, ErrorBanner, InfoGrid, Loading, Timeline } from "../../components/Display";
import { PageHeader } from "../../components/Layout";

export function useLostCase(id: string | undefined) {
  return useResource(() => api.get<Detail>(`/v1/reception/lost-items/${id}`), [id]);
}

export function claimText(c: Detail) {
  const d = c.description;
  return [itemText({ category: c.category, brand: d.brand, color: d.color }), d.distinctive].filter(Boolean).join(" · ") || c.category;
}

const BANNER: Record<string, { title: string; text: string }> = {
  searching: { title: "En búsqueda", text: "Todavía no hay un hallazgo vinculado. Se compara solo cuando se registra uno nuevo." },
  manual_review: { title: "Revisión manual", text: "Hay coincidencias posibles o falta verificar identidad. Recepción decide antes de emitir un código." },
  awaiting_pickup: { title: "Retiro pendiente", text: "El huésped debe aportar su código. La alerta y la ficha no muestran el código de retiro." },
  delivered: { title: "Objeto entregado", text: "El código se consumió y la custodia quedó liberada." },
};

// S10 · Caso de objeto perdido
export default function LostCaseDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { data: c, error, loading } = useLostCase(id);
  if (loading && !c) return <Loading />;
  if (!c) return <ErrorBanner error={error} />;

  const banner = BANNER[c.status] ?? { title: LOST_STATUS_LABEL[c.status] ?? c.status, text: "" };
  const history = [
    { at: c.created_at, title: "Descripción registrada", detail: "Declaración propia del reclamante" },
    ...(c.free_text ?? "").split("\n").filter((l) => l.startsWith("[Revisión manual")).map((l) => ({ at: null, title: "Revisión manual", detail: l.replace(/^\[|\]/g, "") })),
    c.pickup_expires_at && c.status !== "delivered" && { at: null, title: "Código de retiro emitido", detail: `Un solo uso · vence ${dateTime(c.pickup_expires_at)}` },
    c.delivered_at && { at: c.delivered_at, title: "Objeto entregado", detail: `Recibió: ${c.delivered_to ?? "—"}` },
  ].filter(Boolean) as { at: string | null; title: string; detail: string }[];

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title={`Caso ${c.reference}`}
        subtitle={`${c.claimant} · reclamo de ${c.category} · prioridad ${(PRIORITY_LABEL[c.priority] ?? c.priority).toLowerCase()}`} />
      <Banner title={banner.title}>{banner.text}</Banner>
      <Card title="Información de la operación">
        <InfoGrid items={[
          { label: "Descripción del reclamante", value: claimText(c) },
          { label: "Estadía localizada", value: c.stay ? `${c.stay.reference} · ${dayRange(c.stay.check_in, c.stay.check_out)} · Hab. ${c.stay.room}` : "Sin estadía localizada" },
          { label: "Identidad", value: c.identity_verified ? "Verificada" : "Pendiente de verificación" },
          { label: "Coincidencia", value: c.found_item ? `Vinculado · ${itemRef(c.found_item.id)}` : c.candidates.length ? `${c.candidates.length} candidato(s) en custodia` : "Sin hallazgo compatible" },
          { label: "Custodia", value: c.found_item?.custody ?? "—" },
          { label: "Lugar declarado", value: capitalize(c.description.place) || "—" },
        ]} />
      </Card>
      <Card title="Historial">
        <Timeline items={history.map((h) => ({ title: h.at ? `${dateTime(h.at)} · ${h.title}` : h.title, detail: h.detail }))} />
      </Card>
      <div className="btn-row btn-row--stack">
        {c.status === "awaiting_pickup" && <Button onClick={() => navigate(`/reclamos/${c.id}/entrega`)}>Entregar objeto</Button>}
        {(c.status === "manual_review" || c.status === "searching") && (
          <Button tone={c.status === "manual_review" ? "primary" : "secondary"} onClick={() => navigate(`/reclamos/${c.id}/revision`)}>Revisión manual</Button>
        )}
        <Button tone="secondary" onClick={() => navigate("/reclamos")}>Volver a reclamos</Button>
      </div>
    </>
  );
}

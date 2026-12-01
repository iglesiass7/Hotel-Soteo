import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../../controllers/api";
import { LOST_STATUS_LABEL, PRIORITY_LABEL, capitalize, plural } from "../../../controllers/format";
import { useResource } from "../../../controllers/useResource";
import type { LostCase } from "../../../models/types";
import { Button } from "../../components/Button";
import { EmptyState, ErrorBanner, Loading, RecordRow } from "../../components/Display";
import { SelectField, TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";

const PRIORITY_ORDER: Record<string, number> = { critical: 0, high: 1, normal: 2 };
const OPEN = ["searching", "manual_review", "awaiting_pickup"];

function statusText(c: LostCase) {
  if (c.status === "awaiting_pickup") return "Retiro pendiente";
  const s = LOST_STATUS_LABEL[c.status] ?? c.status;
  return c.priority !== "normal" && OPEN.includes(c.status) ? `${PRIORITY_LABEL[c.priority] ?? c.priority} · ${s.toLowerCase()}` : s;
}

function metaText(c: LostCase) {
  return [
    capitalize(c.category),
    c.stay ? `estadía ${c.stay}` : "sin estadía localizada",
    c.identity_verified ? "identidad verificada" : "identidad pendiente",
    c.found_item_id ? "con hallazgo" : "sin hallazgo",
  ].join(" · ");
}

// S09 · Reclamos de objetos
export default function LostCases() {
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [priority, setPriority] = useState("all");
  const { data, error, loading } = useResource(() => api.get<LostCase[]>("/v1/reception/lost-items"), []);
  const rows = useMemo(() => {
    const t = q.trim().toLowerCase();
    return (data ?? [])
      .filter((c) => priority === "all" || c.priority === priority)
      .filter((c) => !t || c.reference.toLowerCase().includes(t) || c.claimant.toLowerCase().includes(t))
      // Abiertos primero y, dentro de ellos, los más urgentes.
      .sort((a, b) => Number(!OPEN.includes(a.status)) - Number(!OPEN.includes(b.status)) || (PRIORITY_ORDER[a.priority] ?? 3) - (PRIORITY_ORDER[b.priority] ?? 3));
  }, [data, q, priority]);

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Reclamos de objetos" subtitle="Los casos permanecen abiertos hasta su resolución; no vencen por antigüedad." />
      <div className="search-bar" role="search">
        <TextField label="Buscar caso" placeholder="Referencia o nombre" value={q} onChange={(e) => setQ(e.target.value)} help="Ejemplo: LO-MARTIN" />
        <SelectField label="Prioridad" value={priority} onChange={(e) => setPriority(e.target.value)} help="Crítica · alta · normal">
          <option value="all">Todas</option>
          <option value="critical">Crítica</option>
          <option value="high">Alta</option>
          <option value="normal">Normal</option>
        </SelectField>
      </div>
      <ErrorBanner error={error} />
      <section className="records" aria-labelledby="registros">
        <h2 className="section-title" id="registros">Registros · {rows.length}</h2>
        {loading && <Loading />}
        {!loading && rows.length === 0 && <EmptyState title="No hay reclamos" body="Probá con otra referencia o cambiá la prioridad." />}
        {rows.map((c) => (
          <RecordRow key={c.id} title={`${c.reference} · ${c.claimant}`} meta={metaText(c)} status={statusText(c)}
            actions={
              c.status === "manual_review" || c.status === "searching"
                ? <Button tone="outline" onClick={() => navigate(c.status === "manual_review" ? `/reclamos/${c.id}/revision` : `/reclamos/${c.id}`)}>Revisar</Button>
                : <Button tone="outline" onClick={() => navigate(`/reclamos/${c.id}`)}>Ver caso</Button>
            } />
        ))}
        <p className="caption">Mostrando {plural(rows.length, "registro")}</p>
      </section>
    </>
  );
}

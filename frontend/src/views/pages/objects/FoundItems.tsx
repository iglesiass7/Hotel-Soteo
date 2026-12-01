import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../../controllers/api";
import { FOUND_STATUS_LABEL, capitalize, dateTime, itemRef, itemText, plural, shortDay } from "../../../controllers/format";
import { useResource } from "../../../controllers/useResource";
import type { FoundItem, LostCase } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, EmptyState, ErrorBanner, KeyValues, Loading, RecordRow } from "../../components/Display";
import { TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";

function where(i: FoundItem) {
  return i.room ? `Hab. ${i.room}` : capitalize(i.place) || "Sin lugar";
}

// S07 · Objetos encontrados (inventario privado: los rasgos NO se le muestran al reclamante)
export default function FoundItems() {
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const { data, error, loading } = useResource(
    () => Promise.all([api.get<FoundItem[]>("/v1/reception/found-items"), api.get<LostCase[]>("/v1/reception/lost-items")]),
    [],
  );
  const [items, cases] = data ?? [[], []];
  const caseByItem = useMemo(() => new Map(cases.filter((c) => c.found_item_id).map((c) => [c.found_item_id!, c])), [cases]);
  const rows = useMemo(() => {
    const t = q.trim().toLowerCase();
    if (!t) return items;
    return items.filter((i) =>
      [itemRef(i.id), i.category, i.brand, i.color, i.room, i.place, i.custody, shortDay(i.found_at)].some((v) => v?.toLowerCase().includes(t)),
    );
  }, [items, q]);

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Objetos encontrados" subtitle="Inventario privado de hallazgos y ubicación de custodia." />
      <Banner title="Información interna">La descripción y las fotos del inventario no se muestran al reclamante.</Banner>
      <div className="search-bar" role="search">
        <TextField label="Buscar hallazgo" placeholder="Categoría, fecha o referencia" value={q} onChange={(e) => setQ(e.target.value)} help="Solo personal autorizado" />
      </div>
      <ErrorBanner error={error} />
      <section className="records" aria-labelledby="registros">
        <h2 className="section-title" id="registros">Registros · {rows.length}</h2>
        {loading && <Loading />}
        {!loading && rows.length === 0 && (
          <EmptyState title={q ? "No hay resultados" : "Sin hallazgos cargados"} body={q ? "Probá con otra categoría o referencia." : "Cuando el personal encuentre algo, registralo acá."} />
        )}
        {rows.map((i) => {
          const linked = caseByItem.get(i.id);
          const status = linked && i.status === "matched" ? `Vinculado a ${linked.reference}` : FOUND_STATUS_LABEL[i.status] ?? i.status;
          const action = linked ? (
            <Button tone="outline" onClick={() => navigate(`/reclamos/${linked.id}`)}>{i.status === "delivered" ? "Ver historial" : "Ver caso"}</Button>
          ) : (
            <Button tone="outline" onClick={() => setOpen(open === i.id ? null : i.id)} aria-expanded={open === i.id}>
              {open === i.id ? "Ocultar" : "Ver registro"}
            </Button>
          );
          return (
            <div key={i.id} className="record-group">
              <RecordRow title={`${itemRef(i.id)} · ${itemText(i)}`}
                meta={`Encontrado ${shortDay(i.found_at)} · ${where(i)} · ${i.custody}`} status={status} actions={action} />
              {open === i.id && (
                <div className="record-detail">
                  <KeyValues rows={[
                    ["Rasgo distintivo", i.distinctive_feature || "—"],
                    ["Fecha y hora", `${dateTime(i.found_at)} · hora de Mendoza`],
                    ["Lugar", where(i)],
                    ["Custodia", i.custody],
                  ]} />
                </div>
              )}
            </div>
          );
        })}
        <p className="caption">Mostrando {plural(rows.length, "registro")}</p>
      </section>
      <div className="btn-row btn-row--stack">
        <Button onClick={() => navigate("/hallazgos/nuevo")}>Registrar hallazgo</Button>
      </div>
    </>
  );
}

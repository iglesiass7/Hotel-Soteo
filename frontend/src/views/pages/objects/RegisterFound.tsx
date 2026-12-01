import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../../controllers/api";
import { dateTime, itemRef } from "../../../controllers/format";
import { useAction } from "../../../controllers/useResource";
import { Button } from "../../components/Button";
import { Banner, Card, ErrorBanner } from "../../components/Display";
import { TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";

const OUTCOME: Record<string, { title: string; text: string }> = {
  auto_matched_email_sent: {
    title: "Coincidencia única con un reclamo verificado",
    text: "El sistema le envió al huésped un código de retiro por correo. Recepción no ve ese código.",
  },
  review_identity_missing: {
    title: "Posible coincidencia · falta verificar identidad",
    text: "El reclamo pasó a revisión manual. Revisalo en Reclamos antes de emitir un código.",
  },
  review_ambiguous: {
    title: "Hay más de un reclamo compatible",
    text: "Los reclamos pasaron a revisión manual para que recepción decida.",
  },
  no_match: { title: "Hallazgo guardado", text: "Todavía no hay un reclamo compatible. Queda en custodia y se compara con los reclamos nuevos." },
};

interface Result {
  found_item_id: number;
  match_outcome: string;
}

// S08 · Registrar hallazgo
export default function RegisterFound() {
  const navigate = useNavigate();
  const [f, setF] = useState({ category: "", brand: "", color: "", distinctive_feature: "", where: "", custody_location: "" });
  const [result, setResult] = useState<Result | null>(null);
  const now = new Date().toISOString();
  const action = useAction(() => {
    const where = f.where.trim();
    const room = where.match(/^(?:hab(?:itaci[oó]n)?\.?\s*)?(\d{3})$/i)?.[1];
    return api.post<Result>("/v1/reception/found-items", {
      category: f.category.trim(),
      brand: f.brand.trim() || null,
      color: f.color.trim() || null,
      distinctive_feature: f.distinctive_feature.trim() || null,
      room_number: room ?? null,
      place: room ? null : where || null,
      custody_location: f.custody_location.trim(),
      photo_url: null,
    });
  });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await action.run();
    if (r) setResult(r);
  }

  if (result) {
    const o = OUTCOME[result.match_outcome] ?? OUTCOME.no_match;
    return (
      <>
        <PageHeader eyebrow="Recepción / Hotel Soteo" title="Registrar hallazgo" subtitle={`${itemRef(result.found_item_id)} · guardado`} />
        <Banner tone={result.match_outcome === "no_match" ? "ok" : "attention"} title={o.title}>{o.text}</Banner>
        <div className="btn-row btn-row--stack">
          <Button onClick={() => navigate("/hallazgos")}>Ver inventario</Button>
          {result.match_outcome.startsWith("review") && <Button tone="secondary" onClick={() => navigate("/reclamos")}>Ir a reclamos</Button>}
          <Button tone="secondary" onClick={() => { setResult(null); setF({ category: "", brand: "", color: "", distinctive_feature: "", where: "", custody_location: "" }); }}>
            Registrar otro
          </Button>
        </div>
      </>
    );
  }

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Registrar hallazgo" subtitle="Cargá el objeto aunque todavía no exista un reclamo." />
      <form onSubmit={submit} className="stack">
        <Card title="Datos a verificar">
          <div className="form-grid">
            <TextField label="Categoría" placeholder="Teléfono" required value={f.category} onChange={set("category")} help="Obligatorio" />
            <TextField label="Marca" placeholder="Marca de ejemplo" value={f.brand} onChange={set("brand")} help="Datos internos del hallazgo" />
            <TextField label="Color" placeholder="Negro" value={f.color} onChange={set("color")} help="Datos internos del hallazgo" />
            <TextField label="Rasgo distintivo" placeholder="Funda con iniciales AT" value={f.distinctive_feature} onChange={set("distinctive_feature")} help="No revelarlo al reclamante" />
            <TextField label="Fecha del hallazgo" value={`${dateTime(now)} · ahora`} readOnly help="Hora local de Mendoza · la registra el sistema" />
            <TextField label="Lugar / habitación" placeholder="Habitación 205 o lobby" value={f.where} onChange={set("where")} help="Número de habitación o un espacio común" />
            <TextField label="Custodia" placeholder="Armario A · casillero 03" required value={f.custody_location} onChange={set("custody_location")} help="Obligatorio para su localización" />
          </div>
        </Card>
        <ErrorBanner error={action.error} />
        <div className="btn-row btn-row--stack">
          <Button type="submit" busy={action.busy} disabled={!f.category.trim() || !f.custody_location.trim()}>Guardar hallazgo</Button>
          <Button tone="secondary" type="button" onClick={() => navigate("/hallazgos")}>Cancelar</Button>
        </div>
        <p className="caption">Al guardar, el sistema compara el hallazgo con los reclamos abiertos.</p>
      </form>
    </>
  );
}

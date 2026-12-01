import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../../../controllers/api";
import { capitalize, itemRef, itemText, shortDay } from "../../../controllers/format";
import { useAction } from "../../../controllers/useResource";
import { Button } from "../../components/Button";
import { Checkbox } from "../../components/Controls";
import { Banner, Card, EmptyState, ErrorBanner, KeyValues, Loading } from "../../components/Display";
import { TextAreaField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";
import { claimText, useLostCase } from "./LostCaseDetail";

// S32 · Revisión manual de un reclamo
export default function ManualReview() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { data: c, error, loading } = useLostCase(id);
  const [pick, setPick] = useState<number | null>(null);
  const [identity, setIdentity] = useState(false);
  const [note, setNote] = useState("");
  const [sent, setSent] = useState(false);
  const action = useAction(() =>
    api.post(`/v1/reception/lost-items/${id}/verify-and-issue-code`, { found_item_id: pick, identity_checked: identity, note: note.trim() || null }),
  );

  if (loading && !c) return <Loading />;
  if (!c) return <ErrorBanner error={error} />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (await action.run()) setSent(true);
  }

  const title = `Revisión manual · ${c.reference}`;
  if (sent) {
    return (
      <>
        <PageHeader eyebrow="Recepción / Hotel Soteo" title={title} subtitle="Revisión confirmada" />
        <Banner tone="ok" title="Código de retiro enviado al huésped">
          {c.has_email ? "El código va solo al correo verificado; recepción no lo ve. Cuando venga, usá «Entregar objeto»." : "El caso quedó listo para retirar."}
        </Banner>
        <div className="btn-row btn-row--stack">
          <Button onClick={() => navigate(`/reclamos/${c.id}`)}>Ver caso</Button>
          <Button tone="secondary" onClick={() => navigate("/reclamos")}>Volver a reclamos</Button>
        </div>
      </>
    );
  }

  const n = c.candidates.length;
  const canReview = c.status === "manual_review" || c.status === "searching";
  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title={title}
        subtitle={`${c.claimant} · ${n === 0 ? "sin candidatos" : n === 1 ? "un candidato" : `${n} candidatos similares`} · sin código de retiro`} />
      {c.has_email ? (
        <Banner title="No se puede emitir un código automáticamente">Primero verificá identidad, estadía y una coincidencia única con los rasgos declarados.</Banner>
      ) : (
        <Banner title="El reclamo no tiene correo para el código">
          El código de retiro solo se envía por correo. Pedile al reclamante que deje su correo hablando con el asistente y volvé a revisar.
        </Banner>
      )}
      <form onSubmit={submit} className="stack">
        <Card title="Datos a verificar">
          <KeyValues rows={[
            ["Descripción del reclamante", claimText(c)],
            ["Lugar declarado", capitalize(c.description.place) || "—"],
            ["Estadía", c.stay ? `${c.stay.reference} · Hab. ${c.stay.room}` : "Sin estadía localizada · comprobá con documento"],
            ["Identidad", c.identity_verified ? "Verificada con código al correo original" : "Pendiente de verificación"],
          ]} />
          {c.free_text && <p className="caption" style={{ marginTop: "var(--s12)" }}>Declaración: {c.free_text.split("\n")[0]}</p>}
        </Card>
        <Card title="Hallazgo compatible">
          {n === 0 ? (
            <EmptyState title="Sin candidatos en custodia" body="Mantené el caso en búsqueda; se compara solo cuando se registra un hallazgo nuevo." />
          ) : (
            <fieldset className="choice-list">
              <legend className="caption" style={{ marginBottom: "var(--s8)" }}>Elegí un único candidato. No leas los rasgos del inventario al reclamante.</legend>
              {c.candidates.map((i) => (
                <label key={i.id} className="choice">
                  <input type="radio" name="candidate" checked={pick === i.id} onChange={() => setPick(i.id)} disabled={!canReview} />
                  <span>
                    <span className="choice__title">{itemRef(i.id)} · {itemText(i)}{i.strong ? " · coincidencia fuerte" : ""}</span>
                    <br />
                    <span className="choice__meta">
                      {i.distinctive_feature ?? "Sin rasgo"} · {i.room ? `Hab. ${i.room}` : capitalize(i.place) || "—"} · {shortDay(i.found_at)} · {i.custody}
                    </span>
                  </span>
                </label>
              ))}
            </fieldset>
          )}
        </Card>
        <Card title="Comprobación">
          <div className="stack" style={{ gap: "var(--s16)" }}>
            <Checkbox label="Comprobé la identidad del reclamante (documento o código al correo original)" checked={identity} onChange={setIdentity} disabled={!canReview} />
            <TextAreaField label="Motivo de revisión" placeholder="Escribí la comprobación realizada" value={note} onChange={(e) => setNote(e.target.value)}
              help="Queda en el historial del caso con tu nombre y la hora" rows={3} disabled={!canReview} />
          </div>
        </Card>
        <ErrorBanner error={action.error} />
        <div className="btn-row btn-row--stack">
          <Button type="submit" busy={action.busy} disabled={!canReview || !c.has_email || pick === null || !identity || !note.trim()}>Confirmar revisión</Button>
          <Button tone="secondary" type="button" onClick={() => navigate("/reclamos")}>Mantener en búsqueda</Button>
        </div>
      </form>
    </>
  );
}

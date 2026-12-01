import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../../../controllers/api";
import { itemRef } from "../../../controllers/format";
import { useAction } from "../../../controllers/useResource";
import { Button } from "../../components/Button";
import { Checkbox } from "../../components/Controls";
import { Banner, Card, ErrorBanner, Loading } from "../../components/Display";
import { TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";
import { useLostCase } from "./LostCaseDetail";

// S11 · Entregar objeto
export default function DeliverItem() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { data: c, error, loading } = useLostCase(id);
  const [code, setCode] = useState("");
  const [receiver, setReceiver] = useState("");
  const [identity, setIdentity] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const action = useAction(() =>
    api.post<{ custody_released: string }>("/v1/reception/pickups/redeem", { case_id: Number(id), code: code.trim(), receiver_name: receiver.trim(), identity_checked: identity }),
  );

  if (loading && !c) return <Loading />;
  if (!c) return <ErrorBanner error={error} />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await action.run();
    if (r) setDone(r.custody_released);
  }

  const sub = [c.reference, c.found_item && itemRef(c.found_item.id), c.found_item && `Custodia ${c.found_item.custody}`].filter(Boolean).join(" · ");
  if (done) {
    return (
      <>
        <PageHeader eyebrow="Recepción / Hotel Soteo" title="Entregar objeto" subtitle={sub} />
        <Banner tone="ok" title="Objeto entregado">Retiralo de «{done}» y entregalo a {receiver}. El código ya no sirve.</Banner>
        <div className="btn-row btn-row--stack">
          <Button onClick={() => navigate(`/reclamos/${c.id}`)}>Ver caso</Button>
          <Button tone="secondary" onClick={() => navigate("/reclamos")}>Volver a reclamos</Button>
        </div>
      </>
    );
  }

  const canDeliver = c.status === "awaiting_pickup";
  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Entregar objeto" subtitle={sub} />
      <Banner title={canDeliver ? "Verificación necesaria" : "Este caso no está listo para entregar"}>
        {canDeliver ? "Un código vencido, utilizado o de otro caso bloquea la entrega." : "Solo se entrega un objeto con código de retiro emitido."}
      </Banner>
      <form onSubmit={submit} className="stack">
        <Card title="Datos a verificar">
          <div className="form-grid">
            <TextField label="Código aportado por el huésped" type="password" autoComplete="off" autoCapitalize="characters" spellCheck={false} value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase().replace(/\s/g, ""))} help="Se valida al confirmar" required disabled={!canDeliver} />
            <TextField label="Receptor" placeholder="Titular de la estadía" value={receiver} onChange={(e) => setReceiver(e.target.value)}
              help="Para un tercero, verificar autorización" required disabled={!canDeliver} />
          </div>
          <div style={{ marginTop: "var(--s16)" }}>
            <Checkbox label="Comprobé la identidad del titular o la autorización del tercero" checked={identity} onChange={setIdentity} disabled={!canDeliver} />
          </div>
        </Card>
        <ErrorBanner error={action.error} />
        <div className="btn-row btn-row--stack">
          <Button type="submit" busy={action.busy} disabled={!canDeliver || !code.trim() || !receiver.trim() || !identity}>Validar y entregar</Button>
          <Button tone="secondary" type="button" onClick={() => navigate(`/reclamos/${c.id}`)}>Volver al caso</Button>
        </div>
        <p className="caption">El sistema consume el código una sola vez y registra receptor, empleado y fecha.</p>
      </form>
    </>
  );
}

import { useState } from "react";
import { api } from "../../../controllers/api";
import { EMAIL_KIND_LABEL, EMAIL_STATUS_LABEL, dateTime, plural } from "../../../controllers/format";
import { useMe } from "../../../controllers/session";
import { useResource } from "../../../controllers/useResource";
import type { EmailDelivery } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, EmptyState, ErrorBanner, KeyValues, Loading, RecordRow } from "../../components/Display";
import { PageHeader } from "../../components/Layout";

function maskEmail(e: string) {
  const [user, domain] = e.split("@");
  return domain ? `${user.slice(0, 2)}***@${domain}` : e;
}

// S28 · Envíos de correo
export default function Emails() {
  const me = useMe();
  const { data, error, loading } = useResource(() => api.get<EmailDelivery[]>("/v1/admin/emails"), [], 30000);
  const [open, setOpen] = useState<number | null>(null);
  const rows = data ?? [];
  const demo = me.modes?.email === "console";

  return (
    <>
      <PageHeader eyebrow="Recepción / Hotel Soteo" title="Envíos de correo" subtitle="Resultados de envío de cada aviso" />
      {demo ? (
        <Banner title="Modo demo: los correos no salen">Sin clave de Resend, cada aviso queda registrado acá y en la consola del backend, pero no llega a ninguna casilla.</Banner>
      ) : (
        <Banner title="Enviado no significa recibido">
          «Aceptado» indica que Resend tomó el mensaje. Con el webhook configurado, el estado pasa solo a «Entregado» o «Rebotó». Los fallos quedan visibles para revisar.
        </Banner>
      )}
      <ErrorBanner error={error} />
      <section className="records" aria-labelledby="registros">
        <h2 className="section-title" id="registros">Registros · {rows.length}</h2>
        {loading && !data && <Loading />}
        {!loading && rows.length === 0 && <EmptyState title="Todavía no se envió ningún correo" />}
        {rows.map((e) => (
          <div key={e.id} className="record-group">
            <RecordRow title={`EM-${String(e.id).padStart(3, "0")} · ${EMAIL_KIND_LABEL[e.kind] ?? e.kind}${e.booking_reference ? ` · ${e.booking_reference}` : ""}`}
              meta={`${dateTime(e.sent_at ?? e.created_at)} · para ${maskEmail(e.recipient)}`}
              status={["failed", "bounced", "complained", "suppressed"].includes(e.status) ? `${EMAIL_STATUS_LABEL[e.status]} · revisar envío` : EMAIL_STATUS_LABEL[e.status] ?? e.status}
              actions={<Button tone="outline" aria-expanded={open === e.id} onClick={() => setOpen(open === e.id ? null : e.id)}>{open === e.id ? "Ocultar" : "Ver resultado"}</Button>} />
            {open === e.id && (
              <div className="record-detail">
                <KeyValues rows={[
                  ["Asunto", e.subject],
                  ["Destinatario", maskEmail(e.recipient)],
                  ["Estado", EMAIL_STATUS_LABEL[e.status] ?? e.status],
                  ["Detalle", e.error ?? (e.status === "console" ? "Registrado en la consola del backend (modo demo)" : "Sin errores")],
                ]} />
              </div>
            )}
          </div>
        ))}
        <p className="caption">Mostrando {plural(rows.length, "registro")}</p>
      </section>
    </>
  );
}

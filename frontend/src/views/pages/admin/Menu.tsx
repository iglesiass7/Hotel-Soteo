import { useState } from "react";
import { api } from "../../../controllers/api";
import { capitalize, money, plural } from "../../../controllers/format";
import { useMe } from "../../../controllers/session";
import { useAction, useResource } from "../../../controllers/useResource";
import type { MenuItem } from "../../../models/types";
import { Button } from "../../components/Button";
import { Banner, Card, ErrorBanner, Loading, RecordRow } from "../../components/Display";
import { Checkbox } from "../../components/Controls";
import { TextField } from "../../components/Field";
import { PageHeader } from "../../components/Layout";

function statusFor(m: MenuItem) {
  if (!m.available) return "No disponible";
  if (m.stock_qty === 0) return "Agotado";
  return m.allergens_verified ? "Disponible · ficha verificada" : "Disponible · ficha sin verificar";
}

// S22 · Menú y disponibilidad (cocina y administración)
export default function Menu() {
  const me = useMe();
  const { data, error, loading, reload } = useResource(() => api.get<MenuItem[]>("/v1/staff/menu"), []);
  const [editing, setEditing] = useState<MenuItem | null>(null);
  const [f, setF] = useState({ price: "", stock: "", available: true });
  const [notice, setNotice] = useState<string | null>(null);
  const save = useAction(async () => {
    if (!editing) return;
    await api.patch(`/v1/admin/menu/${editing.id}`, {
      price_cents: Math.round(Number(f.price.replace(/\./g, "").replace(",", ".")) * 100),
      stock_qty: Number(f.stock), available: f.available,
    });
    setNotice(`${editing.name}: cambios guardados. El backend revalida stock al crear cada pedido.`);
    setEditing(null);
    await reload();
  });
  const rows = data ?? [];
  const edit = (m: MenuItem) => {
    setEditing(m);
    setNotice(null);
    setF({ price: String(m.price_cents / 100), stock: String(m.stock_qty ?? 0), available: m.available });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const validPrice = Number(f.price.replace(/\./g, "").replace(",", ".")) > 0;

  return (
    <>
      <PageHeader eyebrow={`${me.role === "kitchen" ? "Cocina" : "Administración"} / Hotel Soteo`} title="Menú y disponibilidad" subtitle="Precios, stock y alérgenos vigentes" />
      <Banner title="Almuerzo y cena a la habitación">Los pedidos de 12:00 a 16:59 cuentan como almuerzo y los de 17:00 a 22:30 como cena. Si la reserva tiene esa comida incluida, el pedido queda sin cargo; si no, se registra el total y el cobro queda por definir.</Banner>
      {notice && <Banner tone="ok" title={notice} />}
      {editing && (
        <Card title={`Editar plato · ${editing.name}`}>
          <div className="form-grid">
            <TextField label="Precio (ARS)" inputMode="decimal" value={f.price} onChange={(e) => setF({ ...f, price: e.target.value })} help="Importes de demostración" />
            <TextField label="Stock disponible" type="number" min={0} value={f.stock} onChange={(e) => setF({ ...f, stock: e.target.value })} help="El backend revalida al crear el pedido" />
            <TextField label="Ingredientes y alérgenos" value={`${editing.ingredients}${editing.allergens.length ? ` · alérgenos: ${editing.allergens.join(", ")}` : " · sin alérgenos declarados"}`} readOnly
              help={editing.allergens_verified ? "Ficha verificada por cocina · si hay duda, derivar a una persona" : "Ficha sin verificar · derivar a una persona"} />
            <TextField label="Horario de venta" value={`${editing.sale_from} a ${editing.sale_until}`} readOnly help="Hora de Mendoza" />
          </div>
          <div style={{ marginTop: "var(--s16)" }}>
            <Checkbox label="Disponible para pedir" checked={f.available} onChange={(v) => setF({ ...f, available: v })} />
          </div>
          <ErrorBanner error={save.error} />
          <div className="btn-row btn-row--stack" style={{ marginTop: "var(--s16)" }}>
            <Button busy={save.busy} disabled={!validPrice || f.stock === "" || Number(f.stock) < 0} onClick={() => void save.run()}>Guardar cambios</Button>
            <Button tone="secondary" onClick={() => setEditing(null)}>Cancelar</Button>
          </div>
        </Card>
      )}
      <ErrorBanner error={error} />
      <section className="records" aria-labelledby="registros">
        <h2 className="section-title" id="registros">Registros · {rows.length}</h2>
        {loading && !data && <Loading />}
        {rows.map((m) => (
          <RecordRow key={m.id} title={`${m.name} · ${capitalize(m.category)}`}
            meta={`${money(m.price_cents)} · stock ${m.stock_qty ?? "—"} · venta ${m.sale_from}–${m.sale_until}${m.allergens.length ? ` · contiene ${m.allergens.join(", ")}` : ""}`}
            status={statusFor(m)} actions={<Button tone="outline" onClick={() => edit(m)}>Editar</Button>} />
        ))}
        <p className="caption">Mostrando {plural(rows.length, "registro")}</p>
      </section>
    </>
  );
}

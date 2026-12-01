import { useEffect, useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { ApiError } from "../../controllers/api";
import { homeFor } from "../../controllers/navigation";
import { useSession } from "../../controllers/session";
import { Button } from "../components/Button";
import { Card, ErrorBanner } from "../components/Display";
import { TextField } from "../components/Field";

// S01 · Bienvenido a Soteo
export default function Login() {
  const { me, login } = useSession();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    document.title = "Bienvenido a Soteo";
  }, []);

  if (me) return <Navigate to={homeFor(me.role)} replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const m = await login(username.trim(), password);
      navigate(homeFor(m.role), { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError(0, "No se pudo ingresar."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="main" style={{ minHeight: "100vh" }}>
      <header className="topbar">
        <span className="topbar__brand">SOTEO</span>
        <span className="topbar__right">MENDOZA · 4 ESTRELLAS</span>
      </header>
      <main className="content">
        <header className="page-header">
          <p className="page-header__eyebrow">Personal / Hotel Soteo</p>
          <h1 className="page-header__title">Bienvenido a Soteo</h1>
          <p className="page-header__subtitle">Ingresá a tu espacio de trabajo.</p>
        </header>

        <Card title="Acceso del personal">
          <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: "var(--s16)", alignItems: "flex-start" }}>
            <TextField label="Usuario de trabajo" placeholder="recepcion" autoComplete="username" required
              value={username} onChange={(e) => setUsername(e.target.value)} help="Usá tu cuenta asignada (demo: recepcion, limpieza1, cocina, admin…)" />
            <TextField label="Contraseña" type={show ? "text" : "password"} autoComplete="current-password" required
              value={password} onChange={(e) => setPassword(e.target.value)}
              help={
                <button type="button" className="topbar__link" style={{ color: "var(--color-muted)", padding: 0 }} onClick={() => setShow((s) => !s)}
                  aria-pressed={show}>
                  {show ? "Ocultar contraseña" : "Mostrar contraseña"}
                </button>
              } />
            <ErrorBanner error={error} />
            <Button type="submit" busy={busy}>Ingresar</Button>
            <p className="muted" style={{ fontSize: 14 }}>¿Necesitás acceso? Contactá a administración.</p>
          </form>
        </Card>

        <Card title="Hospitalidad en cada detalle">
          <p style={{ fontSize: "clamp(20px, 3vw, 30px)", fontWeight: 500 }}>
            Un espacio para coordinar la estadía, acompañar al huésped y resolver cada solicitud.
          </p>
          <p className="strong-bordo">Hotel de cuatro estrellas · Mendoza</p>
          <p className="muted" style={{ fontSize: 14 }}>Entorno de demostración · datos ficticios</p>
        </Card>
        <p className="content__foot">HOTEL SOTEO · CUATRO ESTRELLAS · DEMOSTRACIÓN</p>
      </main>
    </div>
  );
}

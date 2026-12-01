import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { ROLE_LABEL } from "../../controllers/format";
import { homeFor, navFor } from "../../controllers/navigation";
import { NotificationToast } from "../../controllers/notifications";
import { useMe, useSession } from "../../controllers/session";
import { Button } from "./Button";

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  const me = useMe();
  return (
    <nav aria-label={`Navegación · ${ROLE_LABEL[me.role]}`} style={{ display: "flex", flexDirection: "column", gap: "var(--s12)" }}>
      {navFor(me).map((item) => (
        <NavLink key={item.to} to={item.to} className="nav-item" onClick={onNavigate}>
          {item.label}
        </NavLink>
      ))}
    </nav>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const me = useMe();
  const { logout } = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => setMenuOpen(false), [location.pathname]);
  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  return (
    <div className="shell">
      <aside className="sidebar">
        <span className="sidebar__brand">SOTEO</span>
        <span className="sidebar__tagline">HOTEL · CUATRO ESTRELLAS</span>
        <span className="sidebar__section">OPERACIONES</span>
        <NavList />
        <p className="sidebar__foot">
          Datos ficticios
          <br />
          Mendoza · UTC−3
        </p>
      </aside>

      <div className="main">
        <header className="topbar">
          <NavLink to={homeFor(me.role)} className="topbar__brand">
            SOTEO
          </NavLink>
          <div className="topbar__right">
            <span className="topbar__role">
              {ROLE_LABEL[me.role]} · {me.name.split(" (")[0]}
            </span>
            <button type="button" className="topbar__link topbar__logout" onClick={() => void logout().then(() => navigate("/acceso"))}>
              Salir
            </button>
            <Button tone="gold" className="topbar__menu-btn" onClick={() => setMenuOpen(true)} aria-haspopup="dialog">
              Menú
            </Button>
          </div>
        </header>

        <main className="content" id="contenido">
          {children}
          <p className="content__foot">HOTEL SOTEO · CUATRO ESTRELLAS · DEMOSTRACIÓN</p>
        </main>

        <div className="bottombar">
          <Button tone="secondary" onClick={() => navigate(homeFor(me.role))}>
            Inicio
          </Button>
          <Button onClick={() => navigate("/preferencias")}>Mi espacio</Button>
        </div>
      </div>

      {menuOpen && (
        <div className="mobile-menu" onClick={() => setMenuOpen(false)}>
          <div className="mobile-menu__panel" role="dialog" aria-modal="true" aria-label="Menú" onClick={(e) => e.stopPropagation()}>
            <span className="mobile-menu__brand">SOTEO</span>
            <span className="mobile-menu__title">Navegación · {ROLE_LABEL[me.role]}</span>
            <NavList onNavigate={() => setMenuOpen(false)} />
            <Button tone="gold" block onClick={() => { setMenuOpen(false); navigate("/preferencias"); }}>
              Volver a mi espacio
            </Button>
            <button type="button" className="topbar__link" onClick={() => void logout().then(() => navigate("/acceso"))}>
              Cerrar sesión
            </button>
          </div>
        </div>
      )}
      <NotificationToast />
    </div>
  );
}

export function PageHeader({ eyebrow, title, subtitle }: { eyebrow: string; title: string; subtitle?: ReactNode }) {
  useEffect(() => {
    document.title = `${title} · Soteo`;
  }, [title]);
  return (
    <header className="page-header">
      <p className="page-header__eyebrow">{eyebrow}</p>
      <h1 className="page-header__title">{title}</h1>
      {subtitle && <p className="page-header__subtitle">{subtitle}</p>}
    </header>
  );
}

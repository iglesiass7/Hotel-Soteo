import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { homeFor } from "./controllers/navigation";
import { NotificationsProvider } from "./controllers/notifications";
import { SessionProvider, useSession } from "./controllers/session";
import { Loading } from "./views/components/Display";
import { Shell } from "./views/components/Layout";
import Login from "./views/pages/Login";
import { ROUTES } from "./views/pages/routes";

function Protected({ children }: { children: ReactNode }) {
  const { me, checking } = useSession();
  if (checking) return <div className="content"><Loading text="Verificando sesión…" /></div>;
  if (!me) return <Navigate to="/acceso" replace />;
  return <Shell>{children}</Shell>;
}

function Home() {
  const { me } = useSession();
  return <Navigate to={me ? homeFor(me.role) : "/acceso"} replace />;
}

export default function App() {
  return (
    <BrowserRouter basename="/panel">
      <SessionProvider>
        <NotificationsProvider>
          <Routes>
            <Route path="/acceso" element={<Login />} />
            {ROUTES.map(({ path, element }) => (
              <Route key={path} path={path} element={<Protected>{element}</Protected>} />
            ))}
            <Route path="*" element={<Home />} />
          </Routes>
        </NotificationsProvider>
      </SessionProvider>
    </BrowserRouter>
  );
}

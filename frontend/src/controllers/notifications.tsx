import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import type { NotificationItem } from "../models/types";
import { notificationLabel } from "./format";
import { useSession } from "./session";

// Avisos en vivo por SSE (/v1/staff/notifications/stream). El backend decide a quién avisar
// según equipo, pisos y preferencia; acá solo se muestran y se avisa a las pantallas que recarguen.
interface NotificationsValue {
  last: NotificationItem | null;
  tick: number; // cambia con cada aviso: las pantallas lo usan para recargar
  dismiss: () => void;
}

const Ctx = createContext<NotificationsValue>({ last: null, tick: 0, dismiss: () => undefined });

export function NotificationsProvider({ children }: { children: ReactNode }) {
  const { me } = useSession();
  const [last, setLast] = useState<NotificationItem | null>(null);
  const [tick, setTick] = useState(0);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (!me || !me.notifications_enabled) return;
    const es = new EventSource("/v1/staff/notifications/stream", { withCredentials: true });
    es.addEventListener("notification", (ev) => {
      try {
        const n = JSON.parse((ev as MessageEvent).data) as NotificationItem;
        setLast(n);
        setTick((t) => t + 1);
        window.clearTimeout(timer.current);
        timer.current = window.setTimeout(() => setLast(null), 8000);
      } catch {
        /* evento malformado: se ignora */
      }
    });
    return () => es.close();
  }, [me?.id, me?.notifications_enabled]);

  const dismiss = useCallback(() => setLast(null), []);
  return <Ctx.Provider value={{ last, tick, dismiss }}>{children}</Ctx.Provider>;
}

export function useNotifications() {
  return useContext(Ctx);
}

export function NotificationToast() {
  const { last, dismiss } = useNotifications();
  if (!last) return null;
  return (
    <div className="toast" role="status" aria-live="polite">
      <span className="toast__title">{last.priority === "urgent" ? "Aviso urgente" : "Nuevo aviso"}</span>
      <span>{notificationLabel(last)}</span>
      <button type="button" className="topbar__link" onClick={dismiss} style={{ alignSelf: "flex-start", padding: 0 }}>
        Cerrar
      </button>
    </div>
  );
}

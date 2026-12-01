import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import type { Me } from "../models/types";
import { api, ApiError, onUnauthorized } from "./api";

interface SessionValue {
  me: Me | null;
  checking: boolean;
  login: (username: string, password: string) => Promise<Me>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  setMe: (m: Me) => void;
}

const SessionContext = createContext<SessionValue | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [checking, setChecking] = useState(true);

  const refresh = useCallback(async () => {
    try {
      setMe(await api.get<Me>("/v1/staff/me"));
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setMe(null);
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const off = onUnauthorized(() => setMe(null));
    return () => {
      off();
    };
  }, [refresh]);

  const login = useCallback(async (username: string, password: string) => {
    await api.post<Me>("/v1/staff/login", { username, password });
    const full = await api.get<Me>("/v1/staff/me");
    setMe(full);
    return full;
  }, []);

  const logout = useCallback(async () => {
    await api.post("/v1/staff/logout").catch(() => undefined);
    setMe(null);
  }, []);

  return (
    <SessionContext.Provider value={{ me, checking, login, logout, refresh, setMe }}>{children}</SessionContext.Provider>
  );
}

export function useSession(): SessionValue {
  const v = useContext(SessionContext);
  if (!v) throw new Error("useSession fuera de SessionProvider");
  return v;
}

export function useMe(): Me {
  const { me } = useSession();
  if (!me) throw new Error("Sin sesión");
  return me;
}

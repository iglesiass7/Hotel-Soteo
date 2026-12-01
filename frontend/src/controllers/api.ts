// Cliente HTTP del panel. Solo transporta intenciones y devuelve el estado oficial del backend.

export class ApiError extends Error {
  status: number;
  code: string | null;
  data: unknown;
  constructor(status: number, message: string, code: string | null = null, data: unknown = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.data = data;
  }
}

type Listener = () => void;
const unauthorizedListeners = new Set<Listener>();
export function onUnauthorized(fn: Listener) {
  unauthorizedListeners.add(fn);
  return () => unauthorizedListeners.delete(fn);
}

const FRIENDLY: Record<number, string> = {
  401: "Tu sesión venció. Volvé a ingresar.",
  403: "Tu rol no tiene permiso para esta acción.",
  404: "No encontramos ese registro.",
  409: "El estado cambió mientras tanto. Actualizá y volvé a intentar.",
};

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      method,
      credentials: "include",
      headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "No hay conexión con el servidor. Revisá que el backend esté encendido.");
  }
  const text = await res.text();
  const json = text ? safeJson(text) : null;
  if (!res.ok) {
    const detail = json && typeof json === "object" ? (json as { detail?: unknown }).detail : null;
    let message = FRIENDLY[res.status] ?? `Error ${res.status}`;
    let code: string | null = null;
    if (typeof detail === "string") message = detail;
    else if (detail && typeof detail === "object") {
      const d = detail as { message?: string; error_code?: string };
      if (d.message) message = d.message;
      code = d.error_code ?? null;
    }
    if (res.status === 401 && path !== "/v1/staff/login") unauthorizedListeners.forEach((fn) => fn());
    throw new ApiError(res.status, message, code, detail);
  }
  return json as T;
}

function safeJson(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body: unknown = {}) => request<T>("POST", path, body),
  put: <T>(path: string, body: unknown = {}) => request<T>("PUT", path, body),
  patch: <T>(path: string, body: unknown = {}) => request<T>("PATCH", path, body),
};

export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== null && v !== undefined && v !== "") p.set(k, String(v));
  });
  const s = p.toString();
  return s ? `?${s}` : "";
}

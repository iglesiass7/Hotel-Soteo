import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

// El panel se sirve en /panel/. En desarrollo, Vite reenvía la API al backend (puerto 8010),
// así la cookie de sesión queda en el mismo origen y no hace falta CORS.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "SOTEO_");
  const BACKEND = env.SOTEO_BACKEND || "http://127.0.0.1:8010";
  return {
  base: "/panel/",
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/v1": { target: BACKEND, changeOrigin: false },
      "/checkout": { target: BACKEND, changeOrigin: false },
      "/health": { target: BACKEND, changeOrigin: false },
    },
  },
  };
});

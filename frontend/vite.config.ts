import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// In development the API runs on 127.0.0.1:8000 and Vite proxies /api to it (SSE included).
// The target is 127.0.0.1, not "localhost": on many machines Node resolves localhost to the IPv6 address ::1 first,
// uvicorn listens on IPv4 only, and every call then fails. Override with VITE_API_PROXY in frontend/.env.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const target = (env.VITE_API_PROXY || "http://127.0.0.1:8000").replace(/\/$/, "");
  let lastWarning = 0;
  const api = {
    target,
    changeOrigin: true,
    // When nothing answers on the API port, say so in this terminal and send the screens a readable JSON reply
    // (Vite's default is an empty 500, which the screens could only show as "Request failed (500)").
    configure: (proxy: any) => {
      proxy.on("error", (err: any, _req: any, res: any) => {
        const now = Date.now();
        if (now - lastWarning > 10_000) {
          lastWarning = now;
          console.error(
            `\n[GramPool] The API at ${target} is not answering (${err?.code ?? err?.message ?? err}).\n` +
              "  Start it in a second terminal:   cd backend   then   python -m uvicorn app.main:app --port 8000\n" +
              "  Or start both from the project folder:   python run.py\n",
          );
        }
        if (res && typeof res.writeHead === "function" && !res.headersSent && !res.writableEnded) {
          res.writeHead(503, { "Content-Type": "application/json" });
          res.end(
            JSON.stringify({
              detail: `The GramPool API is not running at ${target}. Start the backend, then try again.`,
              offline: true,
            }),
          );
        }
      });
    },
  };
  return {
    plugins: [react(), tailwindcss()],
    resolve: { alias: { "@": path.resolve(__dirname, "./src") } },
    server: { port: 5173, proxy: { "/api": api } },
    preview: { port: 4173, proxy: { "/api": api } },
    build: { chunkSizeWarningLimit: 1500 },
  };
});

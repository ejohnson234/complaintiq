import { defineConfig, loadEnv } from "vite";
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, "..", "");
  return {
    server: {
      host: "0.0.0.0",
      port: 5173,
      strictPort: true,
      allowedHosts: env.PREVIEW_HOST ? [env.PREVIEW_HOST] : [],
      proxy: { "/api": env.VITE_PROXY_TARGET || "http://127.0.0.1:8000" },
    },
  };
});

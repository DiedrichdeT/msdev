import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        // Pipeline/analyse-runs kunnen lang duren; geen proxy-timeout.
        timeout: 0,
        proxyTimeout: 0,
      },
    },
  },
});

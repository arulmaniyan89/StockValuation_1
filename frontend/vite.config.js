import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: parseInt(process.env.PORT || "3000"),
    proxy: {
      "/api": {
        target: "http://localhost:8001",
        changeOrigin: true,
        configure: (proxy) => {
          proxy.on("error", (_err, req, res) => {
            const empty = "[]";
            res.writeHead(200, { "Content-Type": "application/json" });
            res.end(empty);
          });
        },
      },
    },
  },
});

import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

export default defineConfig({
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8001",
        changeOrigin: true
      }
    }
  },
  build: {
    rollupOptions: {
      input: {
        index: fileURLToPath(new URL("./index.html", import.meta.url)),
        calendar: fileURLToPath(new URL("./calendar.html", import.meta.url)),
        dashboard: fileURLToPath(new URL("./dashboard.html", import.meta.url)),
        chart: fileURLToPath(new URL("./chart.html", import.meta.url)),
        candleAnalysis: fileURLToPath(new URL("./candle-analysis.html", import.meta.url)),
        visualization: fileURLToPath(new URL("./visualization.html", import.meta.url)),
        mitigations: fileURLToPath(new URL("./mitigations.html", import.meta.url)),
        interactions: fileURLToPath(new URL("./interactions.html", import.meta.url)),
        relationships: fileURLToPath(new URL("./relationships.html", import.meta.url)),
        shapes: fileURLToPath(new URL("./shapes.html", import.meta.url)),
        trades: fileURLToPath(new URL("./trades.html", import.meta.url)),
        workflow: fileURLToPath(new URL("./workflow.html", import.meta.url))
      }
    }
  }
});

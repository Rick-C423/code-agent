import { fileURLToPath, URL } from "node:url";

import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: {
    proxy: {
      "/health": "http://127.0.0.1:8000",
      "/repo": "http://127.0.0.1:8000",
      "/chat": "http://127.0.0.1:8000",
      "/report": "http://127.0.0.1:8000",
      "/config": "http://127.0.0.1:8000",
      "/traces": "http://127.0.0.1:8000",
    },
  },
  build: {
    outDir: "../app/static/vue",
    emptyOutDir: true,
    cssCodeSplit: false,
    rollupOptions: {
      output: {
        entryFileNames: "assets/app.js",
        chunkFileNames: "assets/[name].js",
        assetFileNames: (assetInfo) => {
          if (assetInfo.name?.endsWith(".css")) return "assets/style.css";
          return "assets/[name][extname]";
        },
      },
    },
  },
});

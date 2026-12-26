// The kit: how a card looks, as one script and one style sheet. The server puts both into the page of a
// tool, and into the still image of a card.
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  publicDir: false,
  build: {
    outDir: "../bregma/web/kit",
    emptyOutDir: true,
    assetsInlineLimit: 0,
    cssCodeSplit: false,
    rollupOptions: {
      input: "src/kit/main.tsx",
      output: { format: "iife", entryFileNames: "kit.js", assetFileNames: "kit.[ext]" },
    },
  },
});

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "../bregma/web",
    emptyOutDir: true,
    // The licences of the packages in the bundle ask to come along with it.
    license: { fileName: "licenses.md" },
    // The server's CSP allows 'self' only: no data: addresses, nothing inline.
    assetsInlineLimit: 0,
    modulePreload: { polyfill: false },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
  },
});

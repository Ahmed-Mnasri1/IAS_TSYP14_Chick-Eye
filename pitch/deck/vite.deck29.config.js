import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

// The 29-slide deck as one file: `npx vite build --config vite.deck29.config.js` writes dist29/deck29.html,
// then tools/embed_media.py inlines its images and videos so it opens offline by double-click.
export default defineConfig({
  base: "./",
  plugins: [viteSingleFile({ removeViteModuleLoader: true })],
  build: {
    outDir: "dist29",
    assetsInlineLimit: () => true,
    chunkSizeWarningLimit: 20000,
    rollupOptions: { input: "deck29.html" },
  },
});

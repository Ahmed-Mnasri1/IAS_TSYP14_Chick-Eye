import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

// Technical proposal slides as one file: `npx vite build --config vite.technical.config.js` writes dist_tech/technical.html,
// then tools/embed_media.py inlines its images and videos so it opens offline by double-click.
export default defineConfig({
  base: "./",
  plugins: [viteSingleFile({ removeViteModuleLoader: true })],
  build: {
    outDir: "dist_tech",
    assetsInlineLimit: () => true,
    chunkSizeWarningLimit: 20000,
    rollupOptions: { input: "technical.html" },
  },
});

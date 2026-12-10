import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

// The 5-minute final deck as one file: `npx vite build --config vite.final5.config.js` writes dist_final5/final5.html,
// then tools/embed_media.py inlines its images and videos so it opens offline by double-click.
export default defineConfig({
  base: "./",
  plugins: [viteSingleFile({ removeViteModuleLoader: true })],
  build: {
    outDir: "dist_final5",
    assetsInlineLimit: () => true,
    chunkSizeWarningLimit: 20000,
    rollupOptions: { input: "final5.html" },
  },
});

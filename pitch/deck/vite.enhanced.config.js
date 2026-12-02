import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

// The enhanced tech slides preview as one file: `npx vite build --config vite.enhanced.config.js` writes dist_enh/enhanced.html,
// then tools/embed_media.py inlines its images and videos so it opens offline by double-click.
export default defineConfig({
  base: "./",
  plugins: [viteSingleFile({ removeViteModuleLoader: true })],
  build: {
    outDir: "dist_enh",
    assetsInlineLimit: () => true,
    chunkSizeWarningLimit: 20000,
    rollupOptions: { input: "enhanced.html" },
  },
});

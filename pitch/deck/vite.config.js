import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

// `npm run build` makes a deck that opens by double-clicking dist/index.html, offline:
// browsers refuse module scripts, fonts and fetched 3D models from file://, so the JS, CSS,
// fonts and GLB models are inlined into the page. Images and videos stay in dist/media/.
export default defineConfig({
  base: "./",
  plugins: [viteSingleFile({ removeViteModuleLoader: true })],
  build: { assetsInlineLimit: () => true, chunkSizeWarningLimit: 20000 },
  server: { port: 5181, strictPort: true },
  preview: { port: 5182, strictPort: true },
});

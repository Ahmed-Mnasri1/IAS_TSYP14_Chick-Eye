import { defineConfig } from "vite";

export default defineConfig({
  base: "./",
  server: { port: 5181, strictPort: true },
  preview: { port: 5182, strictPort: true },
});

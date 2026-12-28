import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vitest/config";

/** Карти міст віддає програма, а під час npm run dev — ця заміна. up — дорога від сторінки до теки проєкту. */
export const cities = (up: string): Plugin => ({
  name: "cities",
  configureServer({ middlewares, config }) {
    middlewares.use("/cities", (request, response) => {
      const { url } = request as { url?: string }; // типів Node.js у проєкті немає
      response.writeHead(302, { Location: `/@fs${config.root}/${up}/omyn/assets/cities${url}` }).end();
    });
  },
});

export default defineConfig({
  base: "./",
  plugins: [react(), cities("..")],
  server: { fs: { allow: [".."] } },
  build: {
    outDir: "../omyn/assets/page", // звідси сторінку бере omyn/desktop/page_files.py
    emptyOutDir: true,
    license: { fileName: "licenses.md" }, // тексти ліцензій усього, що потрапило у збірку: їхні автори цього вимагають
    target: "chrome140", // Chromium у Qt 6.12
    chunkSizeWarningLimit: 1500, // кБ: three.js більший за звичайну межу, а сторінка читає його з диска
  },
  test: { include: ["tests/**/*.test.{ts,tsx}"] },
});

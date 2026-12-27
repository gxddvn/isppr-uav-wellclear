import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  base: "./",
  plugins: [react()],
  build: {
    outDir: "../omyn/assets/page", // звідси сторінку бере omyn/desktop/page_files.py
    emptyOutDir: true,
    license: { fileName: "licenses.md" }, // тексти ліцензій усього, що потрапило у збірку: їхні автори цього вимагають
    target: "chrome140", // Chromium у Qt 6.12
    chunkSizeWarningLimit: 1500, // кБ: three.js більший за звичайну межу, а сторінка читає його з диска
  },
  test: { include: ["tests/**/*.test.ts"] },
});

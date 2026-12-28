// Сторінка-прев'ю: окрема збірка, у теку site. У програму не входить ні вона, ні записані польоти.

import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vitest/config";
import { themes } from "../theme/colors.ts";
import { cities } from "../vite.config.ts";
import { lighter } from "./lighter.ts";

const UP = "../.."; // дорога звідси до теки проєкту
const KYIV = "relation-421866.city.gz";

/** Легша карта Києва поруч зі сторінкою. Під час розробки її заміняє повна. */
const map: Plugin = {
  name: "map",
  apply: "build",
  async generateBundle() {
    const file = await this.fs.readFile(`${this.environment.config.root}/${UP}/omyn/assets/cities/${KYIV}`);
    const rows = (await through(file, new DecompressionStream("gzip")).text()).split("\n");
    const light = through(new TextEncoder().encode(lighter(rows).join("\n")), new CompressionStream("gzip"));
    this.emitFile({ type: "asset", fileName: `cities/${KYIV}`, source: new Uint8Array(await light.arrayBuffer()) });
  },
};

function through(bytes: Uint8Array, stream: CompressionStream | DecompressionStream): Response {
  return new Response(new Blob([bytes as Uint8Array<ArrayBuffer>]).stream().pipeThrough(stream));
}

/** Кольори світлої теми просто в HTML: доки завантажується код, сторінка вже має свій вигляд. */
const firstLook: Plugin = {
  name: "first-look",
  transformIndexHtml(html) {
    const { land, card, text, main, soft } = themes.light;
    const colors = Object.entries({ land, card, text, main, soft }).map(([name, value]) => `--${name}:${value}`);
    return html.replace("<html", `<html style="${colors.join(";")}"`);
  },
};

export default defineConfig({
  base: "./", // сторінка живе не в корені адреси, а в теці з назвою репозиторію
  plugins: [react(), cities(UP), map, firstLook],
  server: { fs: { allow: [UP] } },
  build: {
    outDir: `${UP}/site`,
    emptyOutDir: true,
    license: { fileName: "licenses.md" },
    chunkSizeWarningLimit: 1500, // кБ, як і в самої програми: майже все це three.js
    rolldownOptions: { input: "preview.html" },
  },
});

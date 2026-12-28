// Записані польоти: де лежать і як їх прочитати. Створює їх Python, omyn/contract/recordings.py.

import type { Demo, ProgramMessage, Recording } from "../link";
import { unpacked } from "../scene/map/unpacked";

const FILES = import.meta.glob<string>("./flights/*.flight.gz", { query: "?url", import: "default", eager: true });
const FIRST: Demo = "head_on";

let opened = 0;

/** Запис готового сценарію. Без назви — той, що відкривається першим. */
export async function flightOf(demo = FIRST): Promise<Recording> {
  const address = new URL(FILES[`./flights/${demo}.flight.gz`] as string, document.baseURI).href;
  const recorded = await unpacked(address);
  return read(demo, recorded, ++opened);
}

/** scene — яка це сцена за рахунком: з новим числом камера й вибір починають спочатку. */
export function read(demo: Demo, recorded: string, scene: number): Recording {
  const messages = recorded
    .split("\n")
    .filter(Boolean)
    .map((line) => JSON.parse(line) as ProgramMessage);
  const start = messages.findIndex(({ type }) => type === "frame") + 1;
  const [first] = messages;
  const city = first?.type === "scene" ? first.scenario.city : null;
  return {
    opening: [
      { type: "project", name: null, scene, districts: [], demo },
      // Карта Києва лежить поруч зі сторінкою
      { type: "cities", cities: city ? [{ ...city, name_en: null, region: "", megabytes: 0, shipped: true }] : [] },
      ...messages.slice(0, start),
    ],
    flight: messages.slice(start),
  };
}

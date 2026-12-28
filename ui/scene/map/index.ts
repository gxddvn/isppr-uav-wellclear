// Карта міста на сцені: завантажує файл міста й складає з нього землю, назви й райони з мінімальною висотою.

import type { Group, Object3D } from "three";
import type { MapNow, Scene } from "../../state";
import { discard } from "../discard";
import type { Label } from "../labels";
import type { CityMap } from "./city";
import { labelOf, volumeOf } from "./districts";
import { cityLayer, hideFar, setSharpness } from "./layer";
import { Names, type View } from "./names";
import type { Answer, Asked } from "./worker";

export { setSharpness };

type Scenario = Scene["scenario"];

let last: { readonly city: string; readonly map: CityMap } | null = null; // щоб нова сцена не читала файл знову

export class MapLayer {
  readonly #ground: Object3D;
  readonly #world: Object3D;
  #city: string | null = null; // чия карта зараз на сцені або вже завантажується
  #worker: Worker | null = null;
  #map: CityMap | null = null;
  #flat: Object3D | null = null;
  #names: Names | null = null;
  #heights: Scenario["districts"] = {};
  readonly #volumes = new Map<string, Group>();
  readonly #changed: (map: MapNow | null) => void;

  /** changed — карта вантажиться, вже на сцені або її не прочитано. */
  constructor(ground: Object3D, world: Object3D, changed: (map: MapNow | null) => void) {
    this.#changed = changed;
    this.#ground = ground;
    this.#world = world;
  }

  /** cities — карти, які вже є на цьому комп'ютері: іншої програма не дасть. */
  replace({ city, districts }: Scenario, cities: readonly { readonly id: string }[]): void {
    const wanted = cities.find(({ id }) => id === city?.id)?.id ?? null;
    if (wanted !== this.#city) {
      this.dispose();
      this.#city = wanted;
      if (this.#city) this.#load(this.#city);
      else this.#changed(null);
    }
    if (districts === this.#heights) return;
    this.#heights = districts;
    this.#raise();
  }

  draw(moment: number, view: View, labels: Map<string, Label>): void {
    if (this.#flat) hideFar(this.#flat, view.camera);
    this.#names?.draw(moment, view);
    for (const district of this.#map?.districts ?? []) {
      const height = this.#heights[district.id];
      if (height) labels.set(...labelOf(district, height));
    }
  }

  dispose(): void {
    this.#worker?.terminate();
    this.#worker = null;
    this.#names?.dispose();
    for (const one of [this.#flat, this.#names?.object, ...this.#volumes.values()]) {
      one?.removeFromParent();
      if (one) discard(one);
    }
    this.#volumes.clear();
    this.#map = this.#flat = this.#names = this.#city = null;
    this.#heights = {};
  }

  #load(id: string): void {
    if (last?.city === id) {
      this.#show(id, last.map);
      return;
    }
    this.#changed({ city: id, stage: "loading", share: null });
    this.#worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    this.#worker.onmessage = ({ data }: MessageEvent<Answer>) => {
      if ("share" in data) {
        this.#changed({ city: id, stage: "loading", share: data.share });
        return;
      }
      this.#worker?.terminate();
      this.#worker = null;
      if ("problem" in data) {
        console.error(`Карту ${id} не прочитано: ${data.problem}`);
        this.#changed({ city: id, stage: "failed", share: null });
      } else {
        last = { city: id, map: data };
        this.#show(id, data);
      }
    };
    const address = new URL(`cities/${id.replace("/", "-")}.city.gz`, document.baseURI).href;
    this.#worker.postMessage({ address } satisfies Asked);
  }

  #show(id: string, map: CityMap): void {
    this.#map = map;
    this.#flat = cityLayer(map);
    this.#names = new Names(map.names);
    this.#ground.add(this.#flat, this.#names.object);
    this.#raise();
    this.#changed({ city: id, stage: "shown", share: 1 });
  }

  /** Об'єми районів, у яких є своя мінімальна висота. */
  #raise(): void {
    for (const one of this.#volumes.values()) {
      one.removeFromParent();
      discard(one);
    }
    this.#volumes.clear();
    for (const district of this.#map?.districts ?? []) {
      const height = this.#heights[district.id];
      if (!height) continue;
      const volume = volumeOf(district, height);
      this.#volumes.set(district.id, volume);
      this.#world.add(volume);
    }
    this.#names?.hide(new Set(this.#volumes.keys())); // їхні назви стоять угорі об'ємів
  }
}

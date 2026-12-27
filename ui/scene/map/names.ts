// Назви на карті. Стоять рівно до глядача й лежать під апаратами, а вулиця підписана вздовж себе.

import { CanvasTexture, Group, Mesh, PlaneGeometry, ShaderMaterial, Vector2, Vector3 } from "three";
import { cityName } from "../../texts";
import { colors } from "../../theme";
import { place } from "../axes";
import { ORDER } from "../backdrop";
import { release } from "../renderer";
import type { Name, NameKind } from "./city";

interface Style {
  readonly size: number; // висота літер, точок екрана
  readonly color: "mapText" | "waterText" | "district";
  readonly weight: number;
  readonly room: number; // назване має бути на екрані не менше за таку частку ширини напису
  readonly seen: number; // далі від камери назви немає, метри
  readonly rank: number; // важливіші займають місце першими
}

const STYLES: Record<NameKind, Style> = {
  district: { size: 14, color: "district", weight: 700, room: 0.9, seen: 120_000, rank: 5 },
  water: { size: 12, color: "waterText", weight: 500, room: 0.8, seen: 60_000, rank: 3 },
  park: { size: 11, color: "mapText", weight: 500, room: 0.9, seen: 20_000, rank: 1 },
  major: { size: 12, color: "mapText", weight: 600, room: 1.2, seen: 14_000, rank: 4 },
  middle: { size: 11, color: "mapText", weight: 500, room: 1.2, seen: 6000, rank: 2 },
  street: { size: 11, color: "mapText", weight: 500, room: 1.1, seen: 2500, rank: 0 },
};
const MOST = 40; // більше написів карту вже захаращують
const SPARE = 14; // точок екрана між сусідніми написами
const CHOOSE_MS = 150; // так часто перевіряємо, які назви видно
const FADE_MS = 200;
const KEPT = 300; // стільки готових картинок тримаємо в пам'яті
const HALO = 5; // світла обвідка літер, точок екрана

export interface Spot {
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
  readonly angle: number; // нахил напису на екрані, радіани
}

/** Межі повернутого напису. */
export function around({ x, y, width, height, angle }: Spot): [number, number, number, number] {
  const [cos, sin] = [Math.abs(Math.cos(angle)), Math.abs(Math.sin(angle))];
  const [across, along] = [(width * cos + height * sin) / 2, (width * sin + height * cos) / 2];
  return [x - across, y - along, x + across, y + along];
}

/** Які написи помістяться, не торкаючись один одного. Перші важливіші. */
export function placed<T extends Spot>(spots: Iterable<T>, most: number): T[] {
  const chosen: T[] = [];
  const taken: [number, number, number, number][] = [];
  for (const spot of spots) {
    if (chosen.length >= most) break;
    const [left, top, right, bottom] = around(spot);
    const free = taken.every(
      (one) =>
        left > one[2] + SPARE || right < one[0] - SPARE || top > one[3] + SPARE / 2 || bottom < one[1] - SPARE / 2,
    );
    if (!free) continue;
    chosen.push(spot);
    taken.push([left, top, right, bottom]);
  }
  return chosen;
}

/** Нахил, за якого напис не догори дриґом. */
export function readable(angle: number): number {
  const turn = Math.atan2(Math.sin(angle), Math.cos(angle));
  return turn > Math.PI / 2 ? turn - Math.PI : turn <= -Math.PI / 2 ? turn + Math.PI : turn;
}

export interface View {
  readonly width: number;
  readonly height: number;
  readonly camera: Vector3;
  readonly perPixel: (at: Vector3) => number;
  readonly onScreen: (at: { x: number; y: number; altitude: number }) => { x: number; y: number } | null;
}

interface Drawn {
  readonly mesh: Mesh<PlaneGeometry, ShaderMaterial>;
  wanted: boolean;
}

interface Picture {
  readonly texture: CanvasTexture;
  readonly width: number;
  readonly height: number;
}

export class Names {
  readonly object = new Group();
  readonly #names: readonly Name[];
  readonly #quad = new PlaneGeometry(1, 1);
  readonly #pictures = new Map<Name, Picture>();
  readonly #drawn = new Map<Name, Drawn>();
  readonly #screen = { value: new Vector2(1, 1) };
  readonly #sizes = new Map<Name, number>();
  readonly #pen: CanvasRenderingContext2D;
  readonly #font: string;
  #hidden: ReadonlySet<string> = new Set();
  #chosenAt = 0;
  #drawnAt = 0;

  constructor(names: readonly Name[]) {
    this.#pen = document.createElement("canvas").getContext("2d") as CanvasRenderingContext2D;
    this.#font = getComputedStyle(document.body).fontFamily;
    this.#names = names.toSorted((one, other) => rank(other) - rank(one) || other.size - one.size);
  }

  /** Райони, назву яких пише хтось інший. */
  hide(districts: ReadonlySet<string>): void {
    this.#hidden = districts;
  }

  draw(moment: number, view: View): void {
    if (moment - this.#chosenAt > CHOOSE_MS) {
      this.#chosenAt = moment;
      this.#choose(view);
    }
    const step = Math.min((moment - this.#drawnAt) / FADE_MS, 1);
    this.#drawnAt = moment;
    this.#screen.value.set(view.width, view.height);
    for (const [name, { mesh, wanted }] of this.#drawn) {
      const { strength, angle } = mesh.material.uniforms as Record<"strength" | "angle", { value: number }>;
      strength.value = Math.min(Math.max(strength.value + (wanted ? step : -step), 0), 1);
      if (!wanted && strength.value === 0) this.#remove(name, mesh);
      else angle.value = this.#angle(name, view, view.onScreen(ground(name)));
    }
  }

  dispose(): void {
    for (const [name, { mesh }] of this.#drawn) this.#remove(name, mesh);
    for (const { texture } of this.#pictures.values()) texture.dispose();
    this.#pictures.clear();
    this.#quad.dispose();
  }

  #choose(view: View): void {
    const at = new Vector3();
    const spots: (Spot & { name: Name })[] = [];
    // Ті, що вже на екрані, вибирають першими серед рівних: інакше написи мигтіли б
    const kept = [...this.#drawn].filter(([, { wanted }]) => wanted).map(([name]) => name);
    const order = [...new Set([...kept, ...this.#names])].sort((one, other) => rank(other) - rank(one));
    for (const name of order) {
      const { seen, room, size } = STYLES[name.kind];
      place(at, ground(name));
      if (at.distanceTo(view.camera) > seen || this.#hidden.has(name.district ?? "")) continue;
      const width = this.#width(name);
      if (name.size / view.perPixel(at) < width * room) continue;
      const pixel = view.onScreen(ground(name));
      if (!pixel || pixel.x < 0 || pixel.y < 0 || pixel.x > view.width || pixel.y > view.height) continue;
      spots.push({ ...pixel, width, height: size, angle: this.#angle(name, view, pixel), name });
    }
    const chosen = new Set(placed(spots, MOST).map(({ name }) => name));
    for (const [name, drawn] of this.#drawn) drawn.wanted = chosen.has(name);
    for (const name of chosen) if (!this.#drawn.has(name)) this.#add(name);
  }

  #angle({ x, y, along }: Name, { onScreen }: View, from: { x: number; y: number } | null): number {
    const to = along && from && onScreen({ x: x + along[0], y: y + along[1], altitude: 0 });
    return to ? readable(Math.atan2(from.y - to.y, to.x - from.x)) : 0;
  }

  #width(name: Name): number {
    const known = this.#sizes.get(name);
    if (known) return known;
    this.#pen.font = this.#fontOf(name);
    const width = this.#pen.measureText(written(name)).width;
    this.#sizes.set(name, width);
    return width;
  }

  #fontOf({ kind }: Name): string {
    return `${STYLES[kind].weight} ${STYLES[kind].size}px ${this.#font}`;
  }

  #add(name: Name): void {
    const { texture, width, height } = this.#picture(name);
    const material = new ShaderMaterial({
      uniforms: {
        picture: { value: texture },
        size: { value: new Vector2(width, height) },
        screen: this.#screen,
        angle: { value: 0 },
        strength: { value: 0 },
      },
      vertexShader: /* glsl */ `
        uniform vec2 size; uniform vec2 screen; uniform float angle; varying vec2 at;
        void main() {
          at = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(0.0, 0.0, 0.0, 1.0);
          vec2 pixel = gl_Position.xy / gl_Position.w * screen * 0.5;
          if (angle == 0.0) pixel = floor(pixel) + fract(size * 0.5); // рівний напис стоїть точно на точках екрана
          vec2 corner = position.xy * size;
          pixel += vec2(corner.x * cos(angle) - corner.y * sin(angle), corner.x * sin(angle) + corner.y * cos(angle));
          gl_Position.xy = pixel / screen * 2.0 * gl_Position.w;
        }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D picture; uniform float strength; varying vec2 at;
        void main() {
          gl_FragColor = texture2D(picture, at) * strength;
        }`,
      depthTest: false,
      depthWrite: false,
      transparent: true,
      premultipliedAlpha: true,
    });
    const mesh = new Mesh(this.#quad, material);
    place(mesh.position, ground(name));
    mesh.frustumCulled = false;
    mesh.renderOrder = ORDER.names;
    this.object.add(mesh);
    this.#drawn.set(name, { mesh, wanted: true });
  }

  #remove(name: Name, mesh: Drawn["mesh"]): void {
    this.object.remove(mesh);
    release(mesh.material);
    this.#drawn.delete(name);
    if (this.#pictures.size <= KEPT) return;
    this.#pictures.get(name)?.texture.dispose();
    this.#pictures.delete(name);
  }

  #picture(name: Name): Picture {
    const ready = this.#pictures.get(name);
    if (ready) return ready;
    const { size, color } = STYLES[name.kind];
    const [width, height] = [Math.ceil(this.#width(name)) + HALO * 2 + 2, Math.ceil(size * 1.5) + HALO * 2];
    const canvas = document.createElement("canvas");
    const sharp = Math.min(window.devicePixelRatio, 2);
    canvas.width = width * sharp;
    canvas.height = height * sharp;
    const pen = canvas.getContext("2d") as CanvasRenderingContext2D;
    pen.scale(sharp, sharp);
    pen.font = this.#fontOf(name);
    pen.textAlign = "center";
    pen.textBaseline = "middle";
    pen.lineJoin = "round";
    pen.lineWidth = HALO;
    pen.strokeStyle = colors().land;
    pen.fillStyle = colors()[color];
    pen.strokeText(written(name), width / 2, height / 2);
    pen.fillText(written(name), width / 2, height / 2);
    const texture = new CanvasTexture(canvas);
    texture.premultiplyAlpha = true;
    texture.generateMipmaps = false;
    texture.anisotropy = 1;
    const picture = { texture, width, height };
    this.#pictures.set(name, picture);
    return picture;
  }
}

const rank = ({ kind }: Name) => STYLES[kind].rank;
const ground = ({ x, y }: Name) => ({ x, y, altitude: 0 });
const written = ({ text, english }: Name) => cityName({ name: text, name_en: english ?? null });

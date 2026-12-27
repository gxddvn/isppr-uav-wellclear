// Пласка карта: області, дороги за важливістю, межі районів. Малюється шарами без перевірки глибини, тому лінії не
// мерехтять одна крізь одну.

import {
  BufferAttribute,
  BufferGeometry,
  Color,
  Group,
  Mesh,
  type Object3D,
  ShaderMaterial,
  Sphere,
  Vector3,
} from "three";
import { type Colors, colors } from "../../theme";
import { HAZE, hazeUniforms, ORDER } from "../backdrop";
import type { CityMap, LineKind } from "./city";
import type { Mesh as Shape } from "./shapes";

const BUILDINGS_SEEN = 26_000; // далі окремі будинки менші за точку екрана, метри

interface Style {
  readonly color: keyof Colors;
  readonly metres: number; // справжня ширина
  readonly least: number; // вужчою за стільки точок екрана лінія не буває
  readonly seen: number; // далі від камери лінію не малюємо, метри
  readonly edge?: number; // обвідка, точок екрана
}

const STYLES: Record<LineKind | "borders", Style> = {
  rivers: { color: "water", metres: 8, least: 0.8, seen: 30_000 },
  paths: { color: "path", metres: 1.6, least: 0.8, seen: 1800 },
  service: { color: "road", metres: 4, least: 0.9, seen: 4000, edge: 0.8 },
  streets: { color: "road", metres: 8, least: 1.2, seen: 13_000, edge: 0.9 },
  middle: { color: "road", metres: 13, least: 1.7, seen: 45_000, edge: 1 },
  major: { color: "roadMajor", metres: 19, least: 2.4, seen: 300_000, edge: 1 },
  rail: { color: "rail", metres: 2, least: 1, seen: 20_000 },
  borders: { color: "district", metres: 3, least: 1.3, seen: 300_000 },
};
/** Спершу обвідки всіх доріг, потім самі дороги: на перехресті вони зливаються, а не перетинають одна одну. */
const DRAWN: readonly (readonly [LineKind, "edge" | "fill"])[] = [
  ["paths", "fill"],
  ["service", "edge"],
  ["streets", "edge"],
  ["middle", "edge"],
  ["major", "edge"],
  ["service", "fill"],
  ["streets", "fill"],
  ["middle", "fill"],
  ["major", "fill"],
  ["rail", "fill"],
];
const BORDER_STRENGTH = 0.55;

const metresPerPixel = { value: 1 }; // на відстані одного метра від камери

/** Карта міста. Перед кожним кадром — hideFar, після зміни вікна — setSharpness. */
export function cityLayer({ areas, lines, borders }: CityMap): Object3D {
  const layer = new Group();
  let order: number = ORDER.map;
  const add = (shapes: readonly Shape[], material: ShaderMaterial) => {
    order += 1;
    for (const shape of shapes) layer.add(flat(shape, material, order));
  };
  add(areas.forests, plain("forest"));
  add(areas.parks, plain("park"));
  add(areas.water, plain("water"));
  add(lines.rivers, ribbon(STYLES.rivers, "fill"));
  add(areas.buildings, plain("buildings", BUILDINGS_SEEN));
  for (const [kind, part] of DRAWN) add(lines[kind], ribbon(STYLES[kind], part));
  add(borders, ribbon(STYLES.borders, "fill", BORDER_STRENGTH));
  return layer;
}

/** focal — скільки точок екрана займає предмет, віддалений на стільки ж, скільки сам завширшки. */
export function setSharpness(focal: number): void {
  metresPerPixel.value = 1 / focal;
}

function flat(
  { positions, sides, indices, box: [west, south, east, north] }: Shape,
  material: ShaderMaterial,
  order: number,
): Mesh {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(positions, 2));
  if (sides) geometry.setAttribute("side", new BufferAttribute(sides, 2));
  geometry.setIndex(new BufferAttribute(indices, 1));
  // Рахуємо самі: three.js шукав би третю координату, а в нас земля пласка
  const middle = new Vector3((west + east) / 2, 0, -(south + north) / 2);
  geometry.boundingSphere = new Sphere(middle, Math.hypot(east - west, north - south) / 2 + 20);
  const mesh = new Mesh(geometry, material);
  mesh.renderOrder = order;
  const { seen } = material.userData as { seen: number | null };
  mesh.userData = { seen, middle, reach: geometry.boundingSphere.radius };
  return mesh;
}

/** Сховати шматки, які з такої відстані однаково не намалюються. */
export function hideFar(layer: Object3D, camera: Vector3): void {
  for (const mesh of layer.children) {
    const { seen, middle, reach } = mesh.userData as { seen: number | null; middle: Vector3; reach: number };
    mesh.visible = seen === null || middle.distanceTo(camera) - reach < seen;
  }
}

const FRAGMENT = /* glsl */ `
  ${HAZE}
  uniform vec3 color; uniform float seen; uniform float strength; varying float away;
  void main() {
    float shown = seen > 0.0 ? 1.0 - smoothstep(seen * 0.6, seen, away) : 1.0;
    gl_FragColor = vec4(hazed(color, away), shown * strength);
    #include <colorspace_fragment>
  }`;

function material(
  color: keyof Colors,
  seen: number | null,
  strength: number,
  vertexShader: string,
  more = {},
): ShaderMaterial {
  const made = new ShaderMaterial({
    uniforms: {
      ...hazeUniforms(),
      color: { value: new Color(colors()[color]) },
      seen: { value: seen ?? 0 },
      strength: { value: strength },
      ...more,
    },
    vertexShader,
    fragmentShader: FRAGMENT,
    depthTest: false,
    depthWrite: false,
    transparent: true, // щоб порядок задавав лише renderOrder
  });
  made.userData = { seen };
  return made;
}

function plain(color: keyof Colors, seen: number | null = null): ShaderMaterial {
  return material(
    color,
    seen,
    1,
    /* glsl */ `
    varying float away;
    void main() {
      vec4 seen = modelViewMatrix * vec4(position.x, 0.0, -position.y, 1.0);
      away = length(seen.xyz);
      gl_Position = projectionMatrix * seen;
    }`,
  );
}

function ribbon({ color, metres, least, seen, edge = 0 }: Style, part: "edge" | "fill", strength = 1): ShaderMaterial {
  return material(
    part === "edge" ? "roadEdge" : color,
    seen,
    strength,
    /* glsl */ `
    attribute vec2 side;
    uniform float metres; uniform float least; uniform float edge; uniform float perPixel;
    varying float away;
    void main() {
      float depth = -(modelViewMatrix * vec4(position.x, 0.0, -position.y, 1.0)).z;
      float pixel = max(depth, 1.0) * perPixel;
      vec2 at = position.xy + side * (max(metres, least * pixel) * 0.5 + edge * pixel);
      vec4 seen = modelViewMatrix * vec4(at.x, 0.0, -at.y, 1.0);
      away = length(seen.xyz);
      gl_Position = projectionMatrix * seen;
    }`,
    {
      metres: { value: metres },
      least: { value: least },
      edge: { value: part === "edge" ? edge : 0 },
      perPixel: metresPerPixel,
    },
  );
}

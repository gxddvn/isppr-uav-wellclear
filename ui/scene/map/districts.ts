// Райони, над якими задано мінімальну висоту: нижче за верх цього об'єму летіти не можна.

import { BufferAttribute, BufferGeometry, Color, DoubleSide, Group, LineSegments, Mesh, ShaderMaterial } from "three";
import { cityName, text } from "../../texts";
import { colors } from "../../theme";
import { HAZE, hazeUniforms } from "../backdrop";
import type { Label } from "../labels";
import type { District } from "./city";
import type { Line } from "./shapes";

const SEEN_THROUGH = { wall: 0.16, top: 0.08, edge: 0.7 };

/** Прозорий об'єм від землі до мінімальної висоти, з дірками там, де їх має сам район. */
export function volumeOf({ walls, top }: District, altitude: number): Group {
  const color = new Color(colors().district);
  const see = (opacity: number) => fading(color, opacity);
  const group = new Group().add(new Mesh(lidOf(top, altitude), see(SEEN_THROUGH.top)));
  for (const wall of walls) {
    const { sides, edge } = wallOf(wall, altitude);
    group.add(new Mesh(sides, see(SEEN_THROUGH.wall)), new LineSegments(edge, see(SEEN_THROUGH.edge)));
  }
  return group;
}

/** Прозорий колір, який удалині зникає в серпанку разом із землею. */
function fading(color: Color, opacity: number): ShaderMaterial {
  return new ShaderMaterial({
    uniforms: { ...hazeUniforms(), color: { value: color }, opacity: { value: opacity } },
    vertexShader: /* glsl */ `
      varying float away;
      void main() {
        vec4 seen = modelViewMatrix * vec4(position, 1.0);
        away = length(seen.xyz);
        gl_Position = projectionMatrix * seen;
      }`,
    fragmentShader: /* glsl */ `
      ${HAZE}
      uniform vec3 color; uniform float opacity; varying float away;
      void main() {
        gl_FragColor = vec4(color, opacity * (1.0 - smoothstep(hazeFrom, hazeTo, away)));
        #include <colorspace_fragment>
      }`,
    transparent: true,
    depthWrite: false,
    side: DoubleSide,
  });
}

export function labelOf({ id, name, english, x, y }: District, altitude: number): [string, Label] {
  return [
    `district ${id}`,
    {
      at: { x, y, altitude },
      gap: 0,
      body: 0,
      weight: 1,
      must: false,
      text: {
        name: cityName({ name, name_en: english ?? null }),
        number: text("not_below", { value: altitude.toFixed(0) }),
        look: "thing",
      },
    },
  ];
}

function lidOf({ positions, indices }: District["top"], altitude: number): BufferGeometry {
  const points = new Float32Array((positions.length / 2) * 3);
  for (let index = 0; index < positions.length / 2; index += 1)
    points.set([positions[index * 2] as number, altitude, -(positions[index * 2 + 1] as number)], index * 3);
  const geometry = new BufferGeometry().setAttribute("position", new BufferAttribute(points, 3));
  return geometry.setIndex(new BufferAttribute(indices, 1));
}

function wallOf(ring: Line, altitude: number): { sides: BufferGeometry; edge: BufferGeometry } {
  const count = ring.length / 2;
  const points = new Float32Array(count * 6);
  const sides: number[] = [];
  const edge: number[] = [];
  for (let index = 0; index < count; index += 1) {
    const [x, y] = [ring[index * 2] as number, ring[index * 2 + 1] as number];
    points.set([x, 0, -y, x, altitude, -y], index * 6);
    const [low, high] = [index * 2, index * 2 + 1];
    const [nextLow, nextHigh] = [((index + 1) % count) * 2, ((index + 1) % count) * 2 + 1];
    sides.push(low, nextLow, high, high, nextLow, nextHigh);
    edge.push(high, nextHigh);
  }
  const position = new BufferAttribute(points, 3);
  return {
    sides: new BufferGeometry().setAttribute("position", position).setIndex(sides),
    edge: new BufferGeometry().setAttribute("position", position).setIndex(edge),
  };
}

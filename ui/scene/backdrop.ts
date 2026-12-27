// Те, на чому стоїть сцена: небо, земля до обрію й сітка, за якою видно відстань.

import { BackSide, Color, Mesh, PlaneGeometry, ShaderMaterial, SphereGeometry } from "three";
import { colors } from "../theme";

/** Земля малюється шарами без перевірки глибини, тому порядок задаємо самі. */
export const ORDER = { sky: -100, land: -90, map: -80, grid: -20, names: -15, shadows: -10 } as const;

const FAR = 400_000; // сторона землі, метри
const CELLS = [100, 1000, 10_000]; // клітинки сітки, метри
const DENSE = 0.12; // більша частка клітинки в одній точці екрана — сітка вже зливається

/** Серпанок росте з відстанню камери: інакше здалеку вицвіла б уся карта. */
export const haze = { value: new Color(), from: { value: 1 }, to: { value: 2 } };

export const HAZE = /* glsl */ `
  uniform vec3 haze; uniform float hazeFrom; uniform float hazeTo;
  vec3 hazed(vec3 color, float away) { return mix(color, haze, smoothstep(hazeFrom, hazeTo, away)); }
`;

export function hazeUniforms() {
  return { haze: { value: haze.value }, hazeFrom: haze.from, hazeTo: haze.to };
}

export function sky(): Mesh {
  const material = new ShaderMaterial({
    uniforms: { top: { value: new Color(colors().sky) }, low: { value: haze.value } },
    vertexShader: /* glsl */ `
      varying vec3 at;
      void main() {
        at = position;
        gl_Position = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0);
        gl_Position.z = 0.0;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 top; uniform vec3 low; varying vec3 at;
      void main() {
        gl_FragColor = vec4(mix(low, top, smoothstep(0.0, 0.35, normalize(at).y)), 1.0);
        #include <colorspace_fragment>
      }`,
    side: BackSide,
    depthTest: false,
    depthWrite: false,
  });
  const mesh = new Mesh(new SphereGeometry(10, 24, 12), material);
  mesh.frustumCulled = false;
  mesh.renderOrder = ORDER.sky;
  return mesh;
}

function ground(order: number, body: string, uniforms: ShaderMaterial["uniforms"], transparent: boolean): Mesh {
  const material = new ShaderMaterial({
    uniforms: { ...hazeUniforms(), ...uniforms },
    vertexShader: /* glsl */ `
      varying vec2 at; varying float away;
      void main() {
        vec4 place = modelMatrix * vec4(position, 1.0);
        at = place.xz;
        vec4 seen = viewMatrix * place;
        away = length(seen.xyz);
        gl_Position = projectionMatrix * seen;
      }`,
    fragmentShader: `${HAZE} varying vec2 at; varying float away;\n${body}`,
    depthTest: false,
    depthWrite: false,
    transparent,
  });
  // Поділено на шматки, щоб відстань до камери рахувалася точно
  const mesh = new Mesh(new PlaneGeometry(FAR, FAR, 64, 64).rotateX(-Math.PI / 2), material);
  mesh.frustumCulled = false;
  mesh.renderOrder = order;
  return mesh;
}

export function land(): Mesh {
  const body = /* glsl */ `
    uniform vec3 color;
    void main() {
      gl_FragColor = vec4(hazed(color, away), 1.0);
      #include <colorspace_fragment>
    }`;
  return ground(ORDER.land, body, { color: { value: new Color(colors().land) } }, false);
}

/** Тонка сітка поверх карти. Коли клітинки 100 м стають замалі, лишаються кілометрові. */
export function grid(): Mesh {
  const lines = CELLS.map((cell) => `line(${cell.toFixed(1)})`).join(", ");
  const body = /* glsl */ `
    uniform vec3 color;
    float line(float cell) {
      vec2 part = at / cell;
      vec2 step = fwidth(part);
      vec2 near = abs(fract(part - 0.5) - 0.5) / step;
      vec2 seen = (1.0 - smoothstep(vec2(0.0), vec2(1.2), near)) * (1.0 - smoothstep(vec2(${DENSE / 2}), vec2(${DENSE}), step));
      return max(seen.x, seen.y);
    }
    void main() {
      vec3 found = vec3(${lines});
      float strength = max(found.x * 0.55, max(found.y * 0.75, found.z * 0.75));
      gl_FragColor = vec4(color, strength * (1.0 - smoothstep(hazeFrom, hazeTo, away)));
      #include <colorspace_fragment>
    }`;
  return ground(ORDER.grid, body, { color: { value: new Color(colors().grid) } }, true);
}

/** Яку клітинку зараз видно найкраще, метри. metres — скільки метрів в одній точці екрана. */
export function visibleCell(metres: number): number {
  return CELLS.find((cell) => metres / cell < DENSE / 2) ?? (CELLS.at(-1) as number);
}

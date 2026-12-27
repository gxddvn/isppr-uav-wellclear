// Товста лінія в просторі: маршрут, прогноз, край зони. Ширина й штрихи — у точках екрана, тому її видно звідусіль.

import {
  type BufferAttribute,
  Color,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  Mesh,
  type Object3D,
  PlaneGeometry,
  ShaderMaterial,
  Vector2,
  Vector3,
  Vector4,
} from "three";
import { place } from "./axes";
import { hazeUniforms } from "./backdrop";
import type { Point } from "./eye";
import { release } from "./renderer";

export interface PathPoint extends Point {
  readonly time: number; // секунда польоту
  readonly distance: number; // метрів від початку: за ними лягають штрихи
}

export interface PathLook {
  readonly color: string;
  readonly width: number; // точок екрана
  readonly dash?: readonly [on: number, off: number]; // точок екрана
  readonly strength?: number; // 1 — непрозора
}

/** Яку частину лінії видно. Усе в секундах польоту. */
export interface Seen {
  readonly since?: number;
  readonly now?: number; // до цієї миті лінія суцільна, далі — штрихами
  readonly till?: number;
  readonly fade?: number; // за стільки секунд до кінця лінія тане
  readonly alarm?: { readonly till: number; readonly color: string } | null; // від now до цієї миті інший колір
}

const FOREVER = 1e9;
const screen = { value: new Vector2(1, 1) }; // одне на всі лінії

/** Скільки точок екрана у вікні й скільки їх займає предмет завширшки як відстань до нього. */
export function setScreen(width: number, height: number, focal: number): void {
  screen.value.set(width, height);
  pixel.value = 1 / focal;
}
const pixel = { value: 1 };

const at = new Vector3();
const corner = new PlaneGeometry(1, 2).translate(0.5, 0, 0); // x — уздовж відрізка, y — убік

export class Path {
  readonly object: Mesh<InstancedBufferGeometry, ShaderMaterial>;

  constructor(points: readonly PathPoint[], look: PathLook, order = 0) {
    this.object = new Mesh(segments(0), material());
    this.object.frustumCulled = false;
    this.object.renderOrder = order;
    this.look(look);
    this.follow(points);
  }

  /** Нові точки. Скільки їх було, стільки й лишилося — пам'ять та сама: лінію між апаратами міняємо щокадру. */
  follow(points: readonly PathPoint[]): void {
    const count = Math.max(points.length - 1, 0);
    if (this.object.geometry.instanceCount !== count) {
      this.object.geometry.dispose();
      this.object.geometry = segments(count);
    }
    const [begin, end, stretch] = ["begin", "end", "stretch"].map((name) =>
      this.object.geometry.getAttribute(name),
    ) as [BufferAttribute, BufferAttribute, BufferAttribute];
    for (let index = 0; index < count; index += 1) {
      const [from, to] = [points[index], points[index + 1]] as [PathPoint, PathPoint];
      place(at, from).toArray(begin.array, index * 3);
      place(at, to).toArray(end.array, index * 3);
      stretch.array.set([from.time, to.time, from.distance, to.distance], index * 4);
    }
    for (const one of [begin, end, stretch]) one.needsUpdate = true;
  }

  look({ color, width, dash = [1, 0], strength = 1 }: PathLook): void {
    const { uniforms } = this.object.material;
    uniforms.color?.value.set(color);
    uniforms.dash?.value.set(...dash);
    Object.assign(uniforms.width ?? {}, { value: width });
    Object.assign(uniforms.strength ?? {}, { value: strength });
  }

  see({ since = -FOREVER, now = -FOREVER, till = FOREVER, fade = 0, alarm = null }: Seen): void {
    const { uniforms } = this.object.material;
    uniforms.seen?.value.set(since, now, till, fade);
    Object.assign(uniforms.alarmTill ?? {}, { value: alarm ? alarm.till : -FOREVER });
    if (alarm) uniforms.alarmColor?.value.set(alarm.color);
  }

  addTo(parent: Object3D): this {
    parent.add(this.object);
    return this;
  }

  dispose(): void {
    this.object.removeFromParent();
    this.object.geometry.dispose();
    release(this.object.material);
  }
}

function segments(count: number): InstancedBufferGeometry {
  const geometry = new InstancedBufferGeometry();
  // Свої, а не спільні: dispose однієї лінії стер би їх у відеокарті для всіх
  const { index, attributes } = corner.clone();
  geometry.setIndex(index);
  geometry.setAttribute("position", attributes.position as BufferAttribute);
  geometry.setAttribute("begin", new InstancedBufferAttribute(new Float32Array(count * 3), 3));
  geometry.setAttribute("end", new InstancedBufferAttribute(new Float32Array(count * 3), 3));
  geometry.setAttribute("stretch", new InstancedBufferAttribute(new Float32Array(count * 4), 4));
  geometry.instanceCount = count;
  return geometry;
}

function material(): ShaderMaterial {
  return new ShaderMaterial({
    uniforms: {
      ...hazeUniforms(),
      screen,
      pixel,
      color: { value: new Color() },
      alarmColor: { value: new Color() },
      alarmTill: { value: -FOREVER },
      width: { value: 1 },
      strength: { value: 1 },
      dash: { value: new Vector2(1, 0) },
      seen: { value: new Vector4(-FOREVER, -FOREVER, FOREVER, 0) },
    },
    vertexShader: /* glsl */ `
      attribute vec3 begin; attribute vec3 end; attribute vec4 stretch;
      uniform vec2 screen; uniform float width;
      varying float time; varying float along; varying float depth;
      const float NEAR = -0.1;
      void main() {
        vec4 a = modelViewMatrix * vec4(begin, 1.0);
        vec4 b = modelViewMatrix * vec4(end, 1.0);
        gl_Position = vec4(0.0, 0.0, 2.0, 1.0); // відрізок цілком позаду камери не малюємо
        if (a.z > NEAR && b.z > NEAR) return;
        float from = a.z > NEAR ? (NEAR - a.z) / (b.z - a.z) : 0.0; // а частину позаду відрізаємо
        float to = b.z > NEAR ? (NEAR - a.z) / (b.z - a.z) : 1.0;
        vec4 p = projectionMatrix * mix(a, b, from);
        vec4 q = projectionMatrix * mix(a, b, to);
        vec2 way = (q.xy / q.w - p.xy / p.w) * screen;
        way = length(way) > 0.0 ? normalize(way) : vec2(1.0, 0.0);
        float part = mix(from, to, position.x);
        time = mix(stretch.x, stretch.y, part);
        along = mix(stretch.z, stretch.w, part);
        depth = -mix(a.z, b.z, part);
        gl_Position = position.x < 0.5 ? p : q;
        // Трохи задовгі відрізки закривають щілини на поворотах
        vec2 shift = vec2(-way.y, way.x) * position.y + way * (position.x - 0.5) * 0.6;
        gl_Position.xy += shift * width / screen * gl_Position.w;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 color; uniform vec3 alarmColor; uniform float alarmTill; uniform float strength;
      uniform vec2 dash; uniform vec4 seen; uniform float pixel; uniform float hazeFrom; uniform float hazeTo;
      varying float time; varying float along; varying float depth;
      void main() {
        if (time < seen.x || time > seen.z) discard;
        // Штрих у метрах більшає вдвічі разом із відстанню: на екрані він майже однаковий і не повзе
        float metres = exp2(floor(log2(max(depth, 1.0) * pixel) + 0.5));
        if (time > seen.y && mod(along, (dash.x + dash.y) * metres) > dash.x * metres) discard;
        float shown = seen.w > 0.0 ? 1.0 - smoothstep(seen.z - seen.w, seen.z, time) : 1.0;
        vec3 own = time > seen.y && time < alarmTill ? alarmColor : color;
        gl_FragColor = vec4(own, strength * shown * (1.0 - smoothstep(hazeFrom, hazeTo, depth)));
        #include <colorspace_fragment>
      }`,
    transparent: true,
    depthWrite: false,
  });
}

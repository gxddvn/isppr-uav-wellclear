// Малюнки моделей для списку: ті самі моделі, що й на сцені, тому списку нічого малювати окремо.

import {
  Box3,
  Color,
  DirectionalLight,
  HemisphereLight,
  type Object3D,
  PerspectiveCamera,
  Scene,
  Sphere,
  Vector3,
  type WebGLRenderer,
  WebGLRenderTarget,
} from "three";
import { isAircraft, LISTED, NEW_SIZE, type Obstacle, type Thing } from "../state";
import { colors } from "../theme";
import { discard } from "./discard";
import { aircraftModel, obstacleModel } from "./models";
import { volume } from "./obstacles";

const SIZE = { width: 208, height: 144 }; // удвічі більше, ніж на екрані: для щільних екранів
const LOOK = { angle: 24, course: -0.6, down: 0.42 }; // поле зору в градусах, звідки дивимося — у радіанах
const THIN = { tower: 9, mast: 5 } as const; // справжні вежа й щогла на малюнку були б рискою, метри

export function pictures(renderer: WebGLRenderer): Partial<Record<Thing, string>> {
  const { width, height } = SIZE;
  const target = new WebGLRenderTarget(width, height, { samples: 4 });
  const camera = new PerspectiveCamera(LOOK.angle, width / height);
  const scene = new Scene();
  const sun = new DirectionalLight("white", 2.4);
  sun.position.set(-0.6, 1, 0.45);
  scene.add(new HemisphereLight("white", colors().roadEdge, 1.3), sun);
  const [paper, seen] = [renderer.getClearColor(new Color()), renderer.getClearAlpha()];
  renderer.setClearColor(0, 0);
  const found: Partial<Record<Thing, string>> = {};
  for (const kind of LISTED) {
    const model = modelOf(kind);
    scene.add(model);
    aim(camera, model);
    renderer.setRenderTarget(target);
    renderer.clear();
    renderer.render(scene, camera);
    const pixels = new Uint8Array(width * height * 4);
    renderer.readRenderTargetPixels(target, 0, 0, width, height, pixels);
    found[kind] = written(pixels);
    model.removeFromParent();
    discard(model);
  }
  renderer.setRenderTarget(null);
  renderer.setClearColor(paper, seen);
  target.dispose();
  return found;
}

function modelOf(kind: Thing): Object3D {
  if (isAircraft(kind)) return aircraftModel(kind);
  const { top, radius } = NEW_SIZE[kind];
  const size = { top, bottom: 0, radius: kind in THIN ? THIN[kind as keyof typeof THIN] : radius };
  return obstacleModel({ kind, ...size } as Obstacle) ?? volume({ ...size, radius: top * 0.6 });
}

/** Модель цілком у кадрі: спереду, трохи збоку й згори. */
function aim(camera: PerspectiveCamera, model: Object3D): void {
  const { center, radius } = new Box3().setFromObject(model).getBoundingSphere(new Sphere());
  const { course, down } = LOOK;
  const away = (radius / Math.sin((LOOK.angle * Math.PI) / 360)) * 0.92;
  const side = new Vector3(Math.sin(course) * Math.cos(down), Math.sin(down), -Math.cos(course) * Math.cos(down));
  camera.position.copy(center).addScaledVector(side, away);
  camera.near = away / 10;
  camera.far = away * 4;
  camera.lookAt(center);
  camera.updateProjectionMatrix();
}

const BRIGHT = Uint8Array.from({ length: 256 }, (_, value) => {
  const part = value / 255; // відеокарта пише в пам'ять лінійні кольори, а екран чекає sRGB
  return Math.round(255 * (part <= 0.0031308 ? part * 12.92 : 1.055 * part ** (1 / 2.4) - 0.055));
});

/** Точки з відеокарти — у картинку. Рядки в них знизу вгору, а кольори вже помножено на прозорість. */
function written(pixels: Uint8Array): string {
  const { width, height } = SIZE;
  const canvas = document.createElement("canvas");
  Object.assign(canvas, SIZE);
  const image = new ImageData(width, height);
  for (let row = 0; row < height; row += 1)
    for (let column = 0; column < width; column += 1) {
      const [from, to] = [((height - 1 - row) * width + column) * 4, (row * width + column) * 4];
      const opacity = pixels[from + 3] ?? 0;
      for (let part = 0; part < 3 && opacity; part += 1)
        image.data[to + part] = BRIGHT[Math.min(Math.round(((pixels[from + part] ?? 0) * 255) / opacity), 255)] ?? 0;
      image.data[to + 3] = opacity;
    }
  canvas.getContext("2d")?.putImageData(image, 0, 0);
  return canvas.toDataURL();
}

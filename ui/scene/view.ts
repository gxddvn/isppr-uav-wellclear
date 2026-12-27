// Сцена: складає шари, ставить камеру й малює кадр. Знає лише стан сторінки, а де працює програма, їй байдуже.

import {
  DirectionalLight,
  HemisphereLight,
  Matrix4,
  PerspectiveCamera,
  Raycaster,
  Scene,
  Vector2,
  Vector3,
  WebGLRenderer,
} from "three";
import type { Obstacle, Store } from "../state";
import { colors } from "../theme";
import { AircraftLayer } from "./aircraft";
import { place } from "./axes";
import { grid, haze, land, sky, visibleCell } from "./backdrop";
import { Caption } from "./caption";
import { axes, type Eye, FIELD_OF_VIEW, fitBest, focal, middle, PITCH, type Point, type Screen, standsAt } from "./eye";
import { FrameRate } from "./frame_rate";
import { type Label, Labels } from "./labels";
import { MapLayer, setSharpness } from "./map";
import type { View } from "./map/names";
import { ObstacleLayer } from "./obstacles";

const CLICK_PIXELS = 5; // більший рух миші між натисканням і відпусканням — уже не клік
const SHARPEST = 2; // більшої щільності точок око не бачить, а відеокарта бачить
const MARGIN = { x: 95, y: 60 }; // точок екрана від краю до крайнього апарата: там ще підпис
const HAZE = { from: 5, to: 22 }; // серпанок починається й закінчується на стількох відстанях камери

export class SceneView {
  readonly #store: Store;
  readonly #container: HTMLElement;
  readonly #renderer = new WebGLRenderer({ antialias: true, stencil: true, powerPreference: "high-performance" });
  // Земля й тіні на ній — окрема сцена, яку малюємо першою: так вони завжди під предметами й не сперечаються з ними
  readonly #ground = new Scene();
  readonly #world = new Scene();
  readonly #camera = new PerspectiveCamera(FIELD_OF_VIEW, 1, 1, 5000);
  readonly #aircraft = new AircraftLayer(this.#world, this.#ground);
  readonly #obstacles = new ObstacleLayer(this.#world);
  readonly #map: MapLayer;
  readonly #labels: Labels;
  readonly #caption: Caption;
  readonly #frameRate: FrameRate | null;
  readonly #resize: ResizeObserver;
  readonly #unsubscribe: () => void;
  readonly #point = new Vector3();
  #screen: Screen = { width: 1, height: 1, free: { left: 0, top: 0, right: 1, bottom: 1 } };
  #eye: Eye | null = null; // null — ще не знаємо, на що дивитися
  #pressed: Vector2 | null = null;

  constructor(container: HTMLElement, store: Store) {
    this.#container = container;
    this.#store = store;
    this.#labels = new Labels(container);
    this.#caption = new Caption(container);
    this.#map = new MapLayer(this.#ground, this.#world, (city) => {
      container.dataset.city = city; // за цим перевірки бачать, що карту намальовано
    });
    this.#frameRate = import.meta.env.DEV ? new FrameRate(container, this.#renderer) : null;
    haze.value.set(colors().haze);
    const sun = new DirectionalLight("white", 2.4);
    sun.position.set(-0.6, 1, 0.45);
    this.#world.add(new HemisphereLight("white", colors().roadEdge, 1.3), sun);
    this.#ground.add(sky(), land(), grid());
    this.#renderer.autoClear = false;

    this.#renderer.setPixelRatio(Math.min(window.devicePixelRatio, SHARPEST));
    container.prepend(this.#renderer.domElement);
    this.#renderer.domElement.addEventListener("pointerdown", this.#press);
    this.#renderer.domElement.addEventListener("pointerup", this.#release);
    this.#resize = new ResizeObserver(() => this.#fit());
    this.#resize.observe(container);
    this.#unsubscribe = store.subscribe(() => this.#update());
    this.#fit();
    this.#update();
    this.#renderer.setAnimationLoop((moment) => this.#draw(moment));
  }

  dispose(): void {
    this.#renderer.setAnimationLoop(null);
    this.#unsubscribe();
    this.#resize.disconnect();
    this.#aircraft.dispose();
    this.#obstacles.dispose();
    this.#map.dispose();
    this.#labels.dispose();
    this.#caption.dispose();
    this.#frameRate?.dispose();
    this.#renderer.dispose();
    this.#renderer.domElement.remove();
  }

  #update(): void {
    const { scene, frame } = this.#store.state();
    if (!scene || !frame) return;
    this.#aircraft.replace(scene.scenario.aircraft);
    this.#obstacles.replace(scene.scenario.obstacles);
    this.#map.replace(scene.scenario);
    if (!this.#eye) this.#eye = fitBest(this.#everything(), PITCH.usual, this.#screen, MARGIN);
  }

  /** Точки, які мають бути на екрані, щоб було видно всю сцену. */
  #everything(): Point[] {
    const { scene, frame, routes } = this.#store.state();
    const { obstacles = [] } = scene?.scenario ?? {};
    return [
      ...(frame?.aircraft ?? []),
      ...obstacles.flatMap(around),
      ...routes.filter(({ ends }) => ends !== null).flatMap(({ points }) => points),
    ];
  }

  #draw(moment: number): void {
    if (!this.#eye) return;
    this.#look(this.#eye);
    const labels = new Map<string, Label>();
    const { selected } = this.#store.state();
    this.#aircraft.draw(this.#store.aircraftAt(moment), { selected, perPixel: this.#perPixel }, labels);
    this.#obstacles.draw(labels);
    this.#map.draw(moment, this.#view(), labels);
    this.#labels.draw(labels, this.#onScreen, this.#screen);
    this.#caption.draw(visibleCell(this.#eye.distance / focal(this.#screen)));
    this.#renderer.clear();
    this.#renderer.render(this.#ground, this.#camera);
    this.#renderer.render(this.#world, this.#camera);
    this.#frameRate?.tick(moment);
  }

  #view(): View {
    const { width, height } = this.#screen;
    return { width, height, camera: this.#camera.position, perPixel: this.#perPixel, onScreen: this.#onScreen };
  }

  /** Поставити камеру three.js туди, звідки дивиться eye. */
  #look(eye: Eye): void {
    const { ahead, right, up } = axes(eye);
    const [x, y, z] = [right, up, ahead].map(([x, y, altitude]) => place(new Vector3(), { x, y, altitude })) as [
      Vector3,
      Vector3,
      Vector3,
    ];
    this.#camera.quaternion.setFromRotationMatrix(new Matrix4().makeBasis(x, y, z.negate()));
    place(this.#camera.position, standsAt(eye));
    this.#camera.near = Math.min(Math.max(eye.distance / 200, 0.5), 50);
    this.#camera.far = Math.max(eye.distance * 40, 20_000);
    const { width, height } = this.#screen;
    const center = middle(this.#screen); // камера дивиться в середину вільного місця, а не всього вікна
    this.#camera.aspect = width / height;
    this.#camera.setViewOffset(width, height, width / 2 - center.x, height / 2 - center.y, width, height);
    this.#camera.updateMatrixWorld();
    haze.from.value = Math.max(eye.distance * HAZE.from, 4000);
    haze.to.value = Math.max(eye.distance * HAZE.to, 18_000);
  }

  readonly #perPixel = (at: Vector3): number => {
    const depth = -this.#point.copy(at).applyMatrix4(this.#camera.matrixWorldInverse).z;
    return Math.max(depth, this.#camera.near) / focal(this.#screen);
  };

  readonly #onScreen = (at: Point): { x: number; y: number } | null => {
    const point = place(this.#point, at).applyMatrix4(this.#camera.matrixWorldInverse);
    if (point.z > -this.#camera.near) return null;
    point.applyMatrix4(this.#camera.projectionMatrix);
    return { x: ((point.x + 1) / 2) * this.#screen.width, y: ((1 - point.y) / 2) * this.#screen.height };
  };

  #fit(): void {
    const { clientWidth: width, clientHeight: height } = this.#container;
    if (!width || !height) return;
    this.#screen = { width, height, free: { left: 0, top: 0, right: width, bottom: height } };
    this.#renderer.setSize(width, height);
    this.#caption.place(this.#screen);
    setSharpness(focal(this.#screen));
  }

  readonly #press = (event: PointerEvent): void => {
    this.#pressed = new Vector2(event.offsetX, event.offsetY);
  };

  readonly #release = (event: PointerEvent): void => {
    const released = new Vector2(event.offsetX, event.offsetY);
    if (this.#pressed && this.#pressed.distanceTo(released) <= CLICK_PIXELS) this.#store.select(this.#under(released));
    this.#pressed = null;
  };

  /** Апарат під курсором: найближчий із тих, у кого влучив промінь. */
  #under({ x, y }: Vector2): string | null {
    const { width, height } = this.#screen;
    const ray = new Raycaster();
    ray.setFromCamera(new Vector2((x / width) * 2 - 1, 1 - (y / height) * 2), this.#camera);
    const [nearest] = ray.intersectObjects(this.#aircraft.targets());
    return nearest ? (nearest.object.userData.id as string) : null;
  }
}

/** Крайні точки перешкоди. */
function around({ x, y, bottom, top, radius }: Obstacle): Point[] {
  const sides = [-radius, radius];
  return sides.flatMap((dx) =>
    sides.flatMap((dy) => [bottom, top].map((altitude) => ({ x: x + dx, y: y + dy, altitude }))),
  );
}

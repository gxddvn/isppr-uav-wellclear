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
import type { AircraftNow, CameraMode, CameraWish, Covered, Obstacle, PageState, Store } from "../state";
import { colors } from "../theme";
import { AircraftLayer } from "./aircraft";
import { place } from "./axes";
import { grid, haze, land, sky, visibleCell } from "./backdrop";
import { Camera, type Memory } from "./camera";
import { Caption } from "./caption";
import { axes, type Eye, FIELD_OF_VIEW, focal, middle, type Pixel, type Point, type Screen, standsAt } from "./eye";
import { FrameRate } from "./frame_rate";
import { type Label, Labels } from "./labels";
import { MapLayer, setSharpness } from "./map";
import type { View } from "./map/names";
import { ObstacleLayer } from "./obstacles";
import { setScreen } from "./path";
import { RouteLayer } from "./routes";
import { ThreatLayer } from "./threats";

const LEAST_FREE = 120; // панелі закрили майже все: камері однаково треба кудись дивитися, точок екрана
const SHARPEST = 2; // більшої щільності точок око не бачить, а відеокарта бачить
const HAZE = { from: 5, to: 22 }; // серпанок починається й закінчується на стількох відстанях камери

export class SceneView {
  readonly #store: Store;
  readonly #container: HTMLElement;
  readonly #renderer = new WebGLRenderer({ antialias: true, stencil: true, powerPreference: "high-performance" });
  // Земля й тіні на ній — окрема сцена, яку малюємо першою: так вони завжди під предметами й не сперечаються з ними
  readonly #ground = new Scene();
  readonly #world = new Scene();
  readonly #lens = new PerspectiveCamera(FIELD_OF_VIEW, 1, 1, 5000);
  readonly #aircraft = new AircraftLayer(this.#world, this.#ground);
  readonly #obstacles = new ObstacleLayer(this.#world, this.#ground);
  readonly #routes = new RouteLayer(this.#world, this.#ground);
  readonly #threats = new ThreatLayer(this.#world);
  readonly #map: MapLayer;
  readonly #labels: Labels;
  readonly #caption: Caption;
  readonly #frameRate: FrameRate | null;
  readonly #resize: ResizeObserver;
  readonly #unsubscribe: () => void;
  readonly #point = new Vector3();
  #covered: Covered | null = null;
  #fitted: Pick<PageState, "scene" | "routes"> = { scene: null, routes: [] }; // за чим шукали місце камері
  #screen: Screen = { width: 1, height: 1, free: { left: 0, top: 0, right: 1, bottom: 1 } };
  readonly #camera: Camera;
  readonly #giveBack: () => void; // віддати камеру

  constructor(container: HTMLElement, store: Store, memory: Memory | null = null) {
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
    this.#renderer.localClippingEnabled = true;

    this.#renderer.setPixelRatio(Math.min(window.devicePixelRatio, SHARPEST));
    container.prepend(this.#renderer.domElement);
    const wishes = {
      clicked: (at: Pixel) => store.select(this.#under(at)),
      changed: (mode: CameraMode, course: number) => store.cameraIs(mode, course),
    };
    this.#camera = new Camera(this.#renderer.domElement, this.#screen, wishes, memory);
    this.#giveBack = store.steers((wish) => this.#steer(wish));
    this.#resize = new ResizeObserver(() => this.#fit());
    this.#resize.observe(container);
    this.#unsubscribe = store.subscribe(() => this.#update());
    this.#fit();
    this.#update();
    this.#renderer.setAnimationLoop((moment) => this.#draw(moment));
  }

  /** Повертає, звідки дивилася камера. */
  dispose(): Memory {
    this.#renderer.setAnimationLoop(null);
    this.#unsubscribe();
    this.#giveBack();
    const memory = this.#camera.dispose();
    this.#resize.disconnect();
    this.#aircraft.dispose();
    this.#obstacles.dispose();
    this.#routes.dispose();
    this.#threats.dispose();
    this.#map.dispose();
    this.#labels.dispose();
    this.#caption.dispose();
    this.#frameRate?.dispose();
    this.#renderer.dispose();
    this.#renderer.forceContextLoss(); // відразу звільнити відеокарту: нову сцену вже створюють
    this.#renderer.domElement.remove();
    delete this.#container.dataset.city;
    return memory;
  }

  #update(): void {
    const { scene, frame, routes, suggestions, covered } = this.#store.state();
    if (covered !== this.#covered) {
      this.#covered = covered;
      this.#fit();
    }
    if (!scene || !frame) return;
    this.#aircraft.replace(scene.scenario.aircraft);
    this.#obstacles.replace(scene.scenario.obstacles);
    this.#routes.replace(routes, scene.scenario.aircraft);
    this.#threats.replace(scene.scenario, suggestions);
    this.#map.replace(scene.scenario);
    if (this.#fitted.scene !== scene || this.#fitted.routes !== routes) this.#camera.refit();
    this.#fitted = { scene, routes };
  }

  #steer(wish: CameraWish): void {
    if (wish === "north") {
      this.#camera.north();
      return;
    }
    const { selected, scene } = this.#store.state();
    const [first] = scene?.scenario.aircraft ?? [];
    if (wish === "follow" && !selected && first) this.#store.select(first.id);
    this.#camera.look(wish);
  }

  /** Вибраний апарат, а за ним ті, хто йому зараз загрожує, і місця, де вони зблизяться. */
  #followed(aircraft: readonly AircraftNow[]): Point[] {
    const { selected, threats } = this.#store.state();
    const followed = aircraft.find(({ id }) => id === selected);
    if (!followed) return [];
    const own = threats.filter(({ one, other }) => one === selected || other === selected);
    const close = own.map(({ one, other }) => (one === selected ? other : one));
    return [followed, ...aircraft.filter(({ id }) => close.includes(id)), ...own];
  }

  /** Точки, які мають бути на екрані, щоб було видно всю сцену. */
  #everything(aircraft: readonly AircraftNow[]): Point[] {
    const { scene, routes, threats } = this.#store.state();
    const { obstacles = [] } = scene?.scenario ?? {};
    return [
      ...aircraft,
      ...threats, // місця найбільшого зближення
      ...obstacles.flatMap(around),
      ...routes.filter(({ ends }) => ends !== null).flatMap(({ points }) => points),
    ];
  }

  #draw(moment: number): void {
    const aircraft = this.#store.aircraftAt(moment);
    const eye = this.#camera.at(moment, {
      all: () => this.#everything(aircraft),
      followed: this.#followed(aircraft),
    });
    if (!eye) return;
    this.#look(eye);
    const labels = new Map<string, Label>();
    const { selected, threats } = this.#store.state();
    const time = this.#store.timeAt(moment);
    const alarms = this.#threats.draw(time, aircraft, threats, labels);
    this.#routes.draw(time, selected, alarms, labels);
    this.#aircraft.draw(aircraft, { selected, perPixel: this.#perPixel }, labels);
    this.#obstacles.draw(labels);
    this.#map.draw(moment, this.#view(), labels);
    this.#caption.draw(visibleCell(eye.distance / focal(this.#screen)));
    this.#labels.draw(labels, this.#onScreen, this.#screen, [this.#caption.box]);
    this.#renderer.clear();
    this.#renderer.render(this.#ground, this.#lens);
    this.#renderer.render(this.#world, this.#lens);
    this.#showCursor();
    this.#frameRate?.tick(moment);
  }

  #view(): View {
    const { width, height } = this.#screen;
    return { width, height, camera: this.#lens.position, perPixel: this.#perPixel, onScreen: this.#onScreen };
  }

  /** Поставити камеру three.js туди, звідки дивиться eye. */
  #look(eye: Eye): void {
    const { ahead, right, up } = axes(eye);
    const [x, y, z] = [right, up, ahead].map(([x, y, altitude]) => place(new Vector3(), { x, y, altitude })) as [
      Vector3,
      Vector3,
      Vector3,
    ];
    this.#lens.quaternion.setFromRotationMatrix(new Matrix4().makeBasis(x, y, z.negate()));
    place(this.#lens.position, standsAt(eye));
    this.#lens.near = Math.min(Math.max(eye.distance / 200, 0.5), 50);
    this.#lens.far = Math.max(eye.distance * 40, 20_000);
    const { width, height } = this.#screen;
    const center = middle(this.#screen); // камера дивиться в середину вільного місця, а не всього вікна
    this.#lens.aspect = width / height;
    this.#lens.setViewOffset(width, height, width / 2 - center.x, height / 2 - center.y, width, height);
    this.#lens.updateMatrixWorld();
    haze.from.value = Math.max(eye.distance * HAZE.from, 4000);
    haze.to.value = Math.max(eye.distance * HAZE.to, 18_000);
  }

  readonly #perPixel = (at: Vector3): number => {
    const depth = -this.#point.copy(at).applyMatrix4(this.#lens.matrixWorldInverse).z;
    return Math.max(depth, this.#lens.near) / focal(this.#screen);
  };

  readonly #onScreen = (at: Point): { x: number; y: number } | null => {
    const point = place(this.#point, at).applyMatrix4(this.#lens.matrixWorldInverse);
    if (point.z > -this.#lens.near) return null;
    point.applyMatrix4(this.#lens.projectionMatrix);
    return { x: ((point.x + 1) / 2) * this.#screen.width, y: ((1 - point.y) / 2) * this.#screen.height };
  };

  #fit(): void {
    const { clientWidth: width, clientHeight: height } = this.#container;
    if (!width || !height) return;
    const { left, top, right, bottom } = this.#store.state().covered;
    const [least, tall] = [Math.max(width - left - right, LEAST_FREE), Math.max(height - top - bottom, LEAST_FREE)];
    this.#screen = { width, height, free: { left, top, right: left + least, bottom: top + tall } };
    this.#renderer.setSize(width, height);
    this.#caption.place(this.#screen);
    this.#camera.resize(this.#screen);
    setSharpness(focal(this.#screen));
    setScreen(width, height, focal(this.#screen));
  }

  /** Курсор каже, що станеться: рука тягне карту, палець вибирає апарат. */
  #showCursor(): void {
    const { cursor, dragging } = this.#camera;
    const style = dragging ? "grabbing" : cursor && this.#under(cursor) ? "pointer" : "grab";
    if (this.#renderer.domElement.style.cursor !== style) this.#renderer.domElement.style.cursor = style;
  }

  /** Апарат під курсором: найближчий із тих, у кого влучив промінь. */
  #under({ x, y }: Pixel): string | null {
    const { width, height } = this.#screen;
    const ray = new Raycaster();
    ray.setFromCamera(new Vector2((x / width) * 2 - 1, 1 - (y / height) * 2), this.#lens);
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

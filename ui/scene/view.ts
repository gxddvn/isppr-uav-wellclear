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
} from "three";
import type { AircraftNow, CameraMode, CameraWish, Covered, Obstacle, PageState, Store } from "../state";
import { colors } from "../theme";
import { AircraftLayer } from "./aircraft";
import { place } from "./axes";
import { grid, haze, land, sky, visibleCell } from "./backdrop";
import { Camera, type Memory } from "./camera";
import { Caption } from "./caption";
import { discard } from "./discard";
import { Editing } from "./editing";
import { axes, type Eye, FIELD_OF_VIEW, focal, middle, type Pixel, type Point, type Screen, standsAt } from "./eye";
import { FrameRate } from "./frame_rate";
import { awayFrom } from "./grips";
import { type Label, Labels } from "./labels";
import { MapLayer, setSharpness } from "./map";
import type { View } from "./map/names";
import { isThin, ObstacleLayer } from "./obstacles";
import { setScreen } from "./path";
import { pictures } from "./pictures";
import { sharedRenderer } from "./renderer";
import { RouteLayer } from "./routes";
import { ThreatLayer } from "./threats";

const LEAST_FREE = 120; // панелі закрили майже все: камері однаково треба кудись дивитися, точок екрана
const THIN = 14; // точок екрана від осі вежі, куди ще можна влучити
const SHARPEST = 2; // більшої щільності точок око не бачить, а відеокарта бачить
const HAZE = { from: 5, to: 22 }; // серпанок починається й закінчується на стількох відстанях камери

export class SceneView {
  readonly #store: Store;
  readonly #container: HTMLElement;
  readonly #renderer = sharedRenderer();
  // Земля й тіні на ній — окрема сцена, яку малюємо першою: так вони завжди під предметами й не сперечаються з ними
  readonly #ground = new Scene();
  readonly #world = new Scene();
  readonly #lens = new PerspectiveCamera(FIELD_OF_VIEW, 1, 1, 5000);
  readonly #aircraft = new AircraftLayer(this.#world, this.#ground);
  readonly #obstacles = new ObstacleLayer(this.#world, this.#ground);
  readonly #routes = new RouteLayer(this.#world, this.#ground);
  readonly #threats = new ThreatLayer(this.#world);
  readonly #editing: Editing;
  readonly #map: MapLayer;
  readonly #labels: Labels;
  readonly #caption: Caption;
  readonly #frameRate: FrameRate | null;
  readonly #resize: ResizeObserver;
  readonly #unsubscribe: () => void;
  readonly #point = new Vector3();
  #covered: Covered | null = null;
  #fitted: Pick<PageState, "scene" | "routes" | "project"> = { scene: null, routes: [], project: null }; // за чим шукали місце камері
  #screen: Screen = { width: 1, height: 1, free: { left: 0, top: 0, right: 1, bottom: 1 } };
  #eye: Eye | null = null; // звідки дивимося в цьому кадрі
  readonly #camera: Camera;
  readonly #giveBack: () => void; // віддати камеру
  readonly #stop = new AbortController();
  readonly #painting: number | null; // малюнки для списку моделей робимо, коли сцена вже на екрані

  constructor(container: HTMLElement, store: Store, memory: Memory | null = null) {
    this.#container = container;
    this.#store = store;
    this.#editing = new Editing(store, this.#world, this.#ground);
    this.#labels = new Labels(container);
    this.#caption = new Caption(container);
    this.#map = new MapLayer(this.#ground, this.#world, (map) => {
      if (map?.stage === "shown") container.dataset.city = map.city; // за цим перевірки бачать, що карту намальовано
      store.mapIs(map);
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
      clicked: (at: Pixel) => this.#editing.put(at) || this.#editing.click(at) || store.select(this.#under(at)),
      taken: (at: Pixel) => this.#editing.grab(at, this.#under(at)),
      dropped: (at: Pixel) => this.#editing.put(at) || store.carry(null), // над небом ставити нікуди
      changed: (mode: CameraMode, course: number) => store.cameraIs(mode, course),
    };
    this.#camera = new Camera(this.#renderer.domElement, this.#screen, wishes, memory);
    this.#giveBack = store.steers({ look: (wish) => this.#steer(wish), middle: () => this.#eye });
    const letGo = (key: KeyboardEvent) => {
      if (key.key === "Escape" && this.#camera.letGo()) key.stopPropagation(); // те, що тягнули, лишається, де було
    };
    window.addEventListener("keydown", letGo, { signal: this.#stop.signal, capture: true });
    this.#painting = store.state().watching // там списку немає
      ? null
      : requestIdleCallback(() => store.paint(pictures(this.#renderer)), { timeout: 1000 });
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
    if (this.#painting !== null) cancelIdleCallback(this.#painting);
    this.#stop.abort();
    this.#unsubscribe();
    this.#giveBack();
    const memory = this.#camera.dispose();
    this.#resize.disconnect();
    this.#aircraft.dispose();
    this.#obstacles.dispose();
    this.#routes.dispose();
    this.#threats.dispose();
    this.#editing.dispose();
    this.#map.dispose();
    this.#labels.dispose();
    this.#caption.dispose();
    this.#frameRate?.dispose();
    for (const rest of [this.#ground, this.#world]) discard(rest); // небо, земля й сітка
    this.#renderer.domElement.remove();
    delete this.#container.dataset.city;
    return memory;
  }

  #update(): void {
    const { scene, frame, routes, covered, project, mode, cities } = this.#store.state();
    if (covered !== this.#covered) {
      this.#covered = covered;
      this.#fit();
    }
    if (!scene || !frame) return;
    this.#routes.replace(routes, scene.scenario.aircraft);
    this.#map.replace(scene.scenario, cities);
    const same = this.#fitted.project?.scene === project?.scene;
    if (this.#fitted.scene !== scene || this.#fitted.routes !== routes) {
      if (same && mode === "edit") this.#camera.stay();
      else this.#camera.refit();
    }
    this.#fitted = { scene, routes, project };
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
    const flying = this.#store.aircraftAt(moment);
    const eye = this.#camera.at(moment, {
      all: () => this.#everything(flying),
      followed: this.#followed(flying),
    });
    if (!eye) return;
    this.#look(eye);
    this.#editing.look({ eye, screen: this.#screen, cursor: this.#camera.cursor, onScreen: this.#onScreen });
    const labels = new Map<string, Label>();
    const { selected, threats, scene, suggestions } = this.#store.state();
    const aircraft = this.#editing.places(flying);
    const all = scene?.scenario.aircraft ?? [];
    const obstacles = this.#editing.obstacles(scene?.scenario.obstacles ?? []);
    this.#aircraft.replace(this.#editing.aircraft(all));
    this.#obstacles.replace(obstacles);
    this.#threats.replace({ aircraft: all, obstacles }, suggestions);
    const time = this.#store.timeAt(moment);
    const alarms = this.#threats.draw(time, aircraft, threats, labels);
    this.#routes.draw(time, this.#editing.moving, alarms);
    this.#aircraft.draw(aircraft, { selected, perPixel: this.#perPixel }, labels);
    this.#obstacles.draw(selected, labels);
    this.#editing.draw(aircraft, obstacles, labels);
    this.#map.draw(moment, this.#view(), labels);
    this.#caption.draw(visibleCell(eye.distance / focal(this.#screen)));
    const { island } = this.#store.state().covered;
    this.#labels.draw(labels, this.#onScreen, this.#screen, [this.#caption.box, ...(island ? [island] : [])]);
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
    this.#eye = eye;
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
    const special = cursor && this.#editing.cursorAt(cursor);
    const style = special ?? (dragging ? "grabbing" : cursor && this.#under(cursor) ? "pointer" : "grab");
    if (this.#renderer.domElement.style.cursor !== style) this.#renderer.domElement.style.cursor = style;
  }

  /** Апарат під курсором: найближчий із тих, у кого влучив промінь. У редакторі — ще й перешкода. */
  #under(at: Pixel): string | null {
    const { width, height } = this.#screen;
    const ray = new Raycaster();
    ray.setFromCamera(new Vector2((at.x / width) * 2 - 1, 1 - (at.y / height) * 2), this.#lens);
    const [nearest] = ray.intersectObjects(this.#aircraft.targets());
    if (nearest) return nearest.object.userData.id as string;
    if (!this.#editing.active) return null;
    const thin = (this.#store.state().scene?.scenario.obstacles ?? []).filter(isThin).find(({ x, y, bottom, top }) => {
      const [from, to] = [bottom, top].map((altitude) => this.#onScreen({ x, y, altitude }));
      return from && to && awayFrom(at, from, to) <= THIN;
    });
    if (thin) return thin.id;
    const [wide] = ray.intersectObjects(this.#obstacles.targets());
    return wide ? ((wide.object.userData.id ?? wide.object.parent?.userData.id) as string) : null;
  }
}

/** Крайні точки перешкоди. */
function around({ x, y, bottom, top, radius }: Obstacle): Point[] {
  const sides = [-radius, radius];
  return sides.flatMap((dx) =>
    sides.flatMap((dy) => [bottom, top].map((altitude) => ({ x: x + dx, y: y + dy, altitude }))),
  );
}

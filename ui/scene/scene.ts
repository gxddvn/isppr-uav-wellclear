// Сцена каркаса: земля, сітка 100 м і прості фігури замість моделей. Справжню сцену робить UW-SCN-001.

import {
  AmbientLight,
  BufferGeometry,
  Color,
  ConeGeometry,
  DirectionalLight,
  GridHelper,
  Group,
  Line,
  LineBasicMaterial,
  Mesh,
  MeshBasicMaterial,
  MeshLambertMaterial,
  PerspectiveCamera,
  Raycaster,
  Scene,
  SphereGeometry,
  Vector2,
  Vector3,
  WebGLRenderer,
} from "three";
import type { Aircraft, Store } from "../state";
import { text } from "../texts";
import { colors } from "../theme";
import { heading, place } from "./axes";

const FIELD = 1000; // сторона поля, метри
const CELL = 100; // клітинка сітки, метри
const SIZE = 30; // довжина фігури, метри: більша за справжній апарат, щоб її було видно здалеку
const CLICK_RADIUS = 25; // метри навколо апарата, куди ще можна влучити
const CLICK_PIXELS = 5; // більший рух миші між натисканням і відпусканням — уже не клік

interface Shown {
  readonly group: Group;
  readonly body: Mesh<BufferGeometry, MeshLambertMaterial>;
  readonly pole: Line<BufferGeometry, LineBasicMaterial>;
  readonly target: Mesh<BufferGeometry, MeshBasicMaterial>;
  readonly label: HTMLElement;
  readonly name: string;
}

export class SceneView {
  readonly #store: Store;
  readonly #container: HTMLElement;
  readonly #renderer = new WebGLRenderer({ antialias: true });
  readonly #scene = new Scene();
  readonly #camera = new PerspectiveCamera(45, 1, 1, 5000);
  readonly #shown = new Map<string, Shown>();
  readonly #resize: ResizeObserver;
  readonly #unsubscribe: () => void;
  readonly #point = new Vector3();
  #aircraft: readonly Aircraft[] = [];
  #pressed: Vector2 | null = null;

  constructor(container: HTMLElement, store: Store) {
    this.#container = container;
    this.#store = store;
    this.#scene.background = new Color(colors().land);
    this.#scene.add(new GridHelper(FIELD, FIELD / CELL, colors().grid, colors().grid));
    const sun = new DirectionalLight("white", 2);
    sun.position.set(200, 500, 300);
    this.#scene.add(new AmbientLight("white", 1.5), sun);
    this.#camera.position.set(0, 420, 620);
    this.#camera.lookAt(0, 40, 0);

    this.#renderer.setPixelRatio(window.devicePixelRatio);
    container.append(this.#renderer.domElement);
    this.#renderer.domElement.addEventListener("pointerdown", this.#press);
    this.#renderer.domElement.addEventListener("pointerup", this.#release);
    this.#resize = new ResizeObserver(() => this.#fit());
    this.#resize.observe(container);
    this.#unsubscribe = store.subscribe(() => this.#update());
    this.#update();
    this.#renderer.setAnimationLoop((moment) => this.#draw(moment));
  }

  dispose(): void {
    this.#renderer.setAnimationLoop(null);
    this.#unsubscribe();
    this.#resize.disconnect();
    this.#replace([]);
    this.#renderer.dispose();
    this.#renderer.domElement.remove();
  }

  #update(): void {
    const { scene, selected } = this.#store.state();
    const aircraft = scene?.scenario.aircraft ?? [];
    if (aircraft !== this.#aircraft) this.#replace(aircraft);
    for (const [id, { body, label }] of this.#shown) {
      body.material.color.set(id === selected ? colors().main : colors().text);
      label.classList.toggle("selected", id === selected);
    }
  }

  #replace(aircraft: readonly Aircraft[]): void {
    for (const { group, body, pole, target, label } of this.#shown.values()) {
      this.#scene.remove(group);
      for (const part of [body, pole, target]) {
        part.geometry.dispose();
        part.material.dispose();
      }
      label.remove();
    }
    this.#shown.clear();
    this.#aircraft = aircraft;
    for (const one of aircraft) this.#shown.set(one.id, this.#create(one));
  }

  #create(aircraft: Aircraft): Shown {
    const group = new Group();
    const shape = new ConeGeometry(SIZE / 3, SIZE, 4).rotateX(-Math.PI / 2).scale(1, 0.4, 1); // носом на північ
    const body = new Mesh(shape, new MeshLambertMaterial({ color: colors().text }));
    const pole = new Line(
      new BufferGeometry().setFromPoints([new Vector3(), new Vector3(0, -1, 0)]),
      new LineBasicMaterial({ color: colors().grid }),
    );
    const target = new Mesh(new SphereGeometry(CLICK_RADIUS, 8, 6), new MeshBasicMaterial({ visible: false }));
    target.userData = { id: aircraft.id };
    group.add(body, pole, target);
    this.#scene.add(group);

    const label = document.createElement("div");
    label.className = "label";
    label.dataset.aircraft = aircraft.id;
    this.#container.append(label);
    return { group, body, pole, target, label, name: `${text(aircraft.kind)} ${aircraft.number}` };
  }

  #draw(moment: number): void {
    for (const now of this.#store.aircraftAt(moment)) {
      const shown = this.#shown.get(now.id);
      if (!shown) continue;
      place(shown.group.position, now);
      shown.body.rotation.y = heading(now.course);
      shown.pole.scale.y = now.altitude; // стійка до землі: видно, над чим апарат
      shown.label.textContent = `${shown.name} · ${text("metres", { value: now.altitude.toFixed(0) })}`;
      const { x, y } = this.#onScreen(shown.group.position);
      shown.label.style.transform = `translate(${x}px, ${y}px) translate(-50%, 24px)`;
    }
    this.#renderer.render(this.#scene, this.#camera);
  }

  #onScreen(position: Vector3): { x: number; y: number } {
    const { clientWidth, clientHeight } = this.#container;
    const point = this.#point.copy(position).project(this.#camera);
    return { x: ((point.x + 1) / 2) * clientWidth, y: ((1 - point.y) / 2) * clientHeight };
  }

  #fit(): void {
    const { clientWidth, clientHeight } = this.#container;
    if (!clientWidth || !clientHeight) return;
    this.#camera.aspect = clientWidth / clientHeight;
    this.#camera.updateProjectionMatrix();
    this.#renderer.setSize(clientWidth, clientHeight);
  }

  readonly #press = (event: PointerEvent): void => {
    this.#pressed = new Vector2(event.offsetX, event.offsetY);
  };

  readonly #release = (event: PointerEvent): void => {
    const released = new Vector2(event.offsetX, event.offsetY);
    if (this.#pressed && this.#pressed.distanceTo(released) <= CLICK_PIXELS) this.#store.select(this.#under(released));
    this.#pressed = null;
  };

  #under(pixel: Vector2): string | null {
    const { clientWidth, clientHeight } = this.#container;
    const ray = new Raycaster();
    ray.setFromCamera(new Vector2((pixel.x / clientWidth) * 2 - 1, 1 - (pixel.y / clientHeight) * 2), this.#camera);
    const [nearest] = ray.intersectObjects([...this.#shown.values()].map(({ target }) => target));
    return nearest ? (nearest.object.userData.id as string) : null;
  }
}

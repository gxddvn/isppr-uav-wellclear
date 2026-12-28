// Стан сторінки: останнє, що сказала програма, і вибраний апарат. Більше сторінка нічого не знає.

import {
  type Aircraft,
  type AircraftNow,
  type CitiesFound,
  type CitiesNow,
  CONTRACT_VERSION,
  type Command,
  type Download,
  type Events,
  type Frame,
  type Link,
  type News,
  type ProblemCode,
  type ProjectNow,
  type Reply,
  type Routes,
  type Scene,
  type SettingsNow,
  type Suggestions,
  type Threats,
} from "../link";
import { changing, inserted, type PointChange, type Stop, stopsOf, without } from "./route";
import { Smooth } from "./smooth";
import { isAircraft, type Thing } from "./things";

/** whole — уся сцена, follow — вибраний апарат, free — людина рухає камеру сама. */
export type CameraMode = "whole" | "follow" | "free";
export type CameraWish = "whole" | "follow" | "north";

/** edit — ставимо апарати й перешкоди, fly — дивимось на політ і рішення. */
export type PageMode = "edit" | "fly";

/** Команда, після якої теперішню сцену буде забуто. */
export type Farewell = Extract<Command, { readonly lose?: boolean }>;

/** Скільки точок екрана від кожного краю вікна закрили панелі. */
export interface Covered {
  readonly left: number;
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
  readonly island: Omit<Covered, "island"> | null; // кнопки камери стоять просто на карті: їхні краї у вікні
}

export interface PageState {
  readonly version: string;
  readonly settings: SettingsNow | null;
  readonly cities: CitiesNow["cities"]; // карти, які вже є на цьому комп'ютері
  readonly found: CitiesFound | null; // відповідь на останній пошук міста
  readonly download: Download | null; // карта, яку завантажуємо. Лишається й потім, доки людина не побачить, чим скінчилося
  readonly citiesOpen: boolean; // людина зараз вибирає місто
  readonly project: ProjectNow | null;
  readonly scene: Scene | null;
  readonly routes: Routes["routes"];
  readonly threats: Threats["threats"];
  readonly suggestions: Suggestions["suggestions"];
  readonly events: Events["events"];
  readonly frame: Frame | null;
  readonly selected: string | null;
  readonly point: number; // яка точка маршруту вибраного. 0 — він сам, далі від першої
  readonly adding: boolean; // кожен клік на карті додає вибраному точку
  readonly mode: PageMode;
  readonly carried: { readonly kind: Thing; readonly pressed: boolean } | null; // що несуть зі списку на карту
  readonly pictures: Partial<Record<Thing, string>>; // малюнки моделей для списку: їх робить сцена
  readonly asking: Farewell | null; // чекає, що людина вирішить із незбереженим
  readonly held: string | null; // чию пораду зараз читають: панель не перескакує на іншу
  readonly camera: { readonly mode: CameraMode; readonly course: number };
  readonly covered: Covered;
  readonly refused: Reply["refused"];
  readonly problem: ProblemCode | Lasting | null;
  readonly map: MapNow | null; // null — місто не вибрано
  readonly watching: boolean; // лише перегляд: політ уже записано, кнопок, які щось міняють, немає
}

/** Карта міста, над яким стоїть сцена. */
export interface MapNow {
  readonly city: string;
  readonly stage: "loading" | "shown" | "failed";
  readonly share: number | null; // скільки файлу вже прочитано, від 0 до 1. null — невідомо
}

// Про ці відмови не кажемо словами: на першу є питання, а другу людина вибрала сама
const SILENT: readonly Reply["refused"][] = ["unsaved", "not_chosen"];

/** Біди, які не минають після наступної вдалої команди: інша версія сторінки й комп'ютер без 3D-графіки. */
type Lasting = "other_version" | "no_graphics";
const LASTING: readonly PageState["problem"][] = ["other_version", "no_graphics"] satisfies Lasting[];

/** Що сказати людині зараз. Біда, яка не минає, поступається свіжій відмові: інакше тієї ніхто не побачить. */
export function trouble({ problem, refused }: Pick<PageState, "problem" | "refused">) {
  return LASTING.includes(problem) ? (refused ?? problem) : (problem ?? refused);
}

/** Що сцена вміє для панелей. */
interface Helm {
  look(wish: CameraWish): void;
  middle(): { readonly x: number; readonly y: number } | null; // місце посеред екрана
}

export class Store {
  #state: PageState = {
    version: "",
    settings: null,
    cities: [],
    found: null,
    download: null,
    citiesOpen: false,
    project: null,
    scene: null,
    routes: [],
    threats: [],
    suggestions: [],
    events: [],
    frame: null,
    selected: null,
    point: 0,
    adding: false,
    mode: "fly",
    carried: null,
    pictures: {},
    asking: null,
    held: null,
    camera: { mode: "whole", course: 0 },
    covered: { left: 0, top: 0, right: 0, bottom: 0, island: null },
    refused: null,
    problem: null,
    map: null,
    watching: false,
  };
  #link: Link | null = null;
  #rewindTo: number | null = null;
  #awaited: string | null = null; // карту якого міста чекають, щоб одразу його відкрити
  #fresh = false; // зараз прийде інша сцена
  #answered: Promise<unknown> = Promise.resolve(); // програма відповіла на все, що ми просили
  #helm: Helm | null = null;
  readonly #smooth = new Smooth();
  readonly #listeners = new Set<() => void>();

  constructor(kind: Partial<Pick<PageState, "watching">> = {}) {
    this.#change(kind);
  }

  readonly state = (): PageState => this.#state;

  readonly subscribe = (listener: () => void): (() => void) => {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  };

  /** Де апарати просто зараз, між знімками. Для сцени: вона питає щокадру. */
  aircraftAt(moment: number): readonly AircraftNow[] {
    return this.#smooth.at(moment);
  }

  /** І яка це секунда польоту. */
  timeAt(moment: number): number {
    return this.#smooth.time(moment);
  }

  async open(link: Link): Promise<void> {
    this.#link = link;
    await this.send({ type: "open" });
  }

  /** Сцену намалювати не вдалося. Решта програми працює, тож людина має побачити чому. */
  cannotDraw(): void {
    this.#change({ problem: "no_graphics" });
  }

  async send(command: Command): Promise<Reply | null> {
    const reply = await this.ask(command);
    if (!reply) return null;
    const refused = SILENT.includes(reply.refused) ? null : reply.refused;
    const { problem } = this.#state; // команда вдалася — отже, попередня помилка вже позаду
    this.#change({ refused, problem: refused || LASTING.includes(problem) ? problem : null });
    return reply;
  }

  /** Те саме, але про відмову каже той, хто питав: поле з числом пояснює її просто під собою. */
  async ask(command: Command): Promise<Reply | null> {
    const reply = this.#link?.send(command);
    this.#answered = Promise.allSettled([this.#answered, reply]);
    return (await reply) ?? null;
  }

  /**
   * Маршрут надсилаємо цілим, тож рахувати його можна лише з того, що вийшло після попередніх правок. Інакше з двох
   * швидких кліків перша точка зникла б.
   */
  #inTurn<Result>(id: string, change: (aircraft: Aircraft) => Promise<Result>): Promise<Result | null> {
    const done = this.#answered.then(() => {
      const aircraft = this.#aircraftBy(id);
      return aircraft && change(aircraft);
    });
    this.#answered = Promise.allSettled([done]);
    return done;
  }

  /** Забути теперішню сцену. Якщо в ній є незбережене, спершу питаємо. */
  async leave(command: Farewell): Promise<void> {
    const reply = await this.send(command);
    if (reply?.refused === "unsaved") this.#change({ asking: command });
  }

  /** Відповідь на питання про незбережене. null — людина передумала. */
  async answer(save: boolean | null): Promise<void> {
    const { asking } = this.#state;
    this.#change({ asking: null });
    if (!asking || save === null) return;
    if (!save) await this.send({ ...asking, lose: true });
    else if ((await this.send({ type: "save_file" }))?.refused === null) await this.send(asking);
  }

  // --- міста ---
  showCities(citiesOpen: boolean): void {
    if (!citiesOpen) this.#awaited = null;
    this.#change({ citiesOpen });
  }

  /** Завантажити карту. Просять її зі списку міст — отже, хочуть туди перейти. */
  async download(id: string): Promise<void> {
    this.#awaited = this.#state.citiesOpen ? id : null;
    await this.send({ type: "download_city", id });
  }

  /** Порожня сцена в цьому місті. Карта вже має бути на комп'ютері. */
  async openCity(id: string): Promise<void> {
    this.#change({ citiesOpen: false });
    await this.leave({ type: "new_scene", city: id });
  }

  async cancelDownload(): Promise<void> {
    await this.send({ type: "cancel_download" });
    this.#change({ download: null });
  }

  /** Карту завантажено. Списку міст відтоді не закривали — отже, чекають саме на неї; інакше сцени не чіпаємо. */
  #loaded(download: Download): void {
    const here = this.#state.scene?.scenario.city?.id === download.id;
    const awaited = this.#awaited === download.id;
    this.#awaited = null;
    this.#change({ download: here || awaited ? null : download });
    if (awaited && here) this.#change({ citiesOpen: false });
    else if (awaited) this.openCity(download.id);
  }

  /** Редактор або політ. Правити можна лише те, що стоїть, тому в редакторі політ зупиняється. */
  async show(mode: PageMode): Promise<void> {
    if (mode === "edit" && this.#state.frame?.state === "flying") await this.send({ type: "pause" });
    this.#change({ mode, carried: null, adding: false });
  }

  async copy(id: string): Promise<void> {
    const reply = await this.send({ type: "copy", id });
    if (reply?.created) this.select(reply.created);
  }

  /** Узяти модель зі списку. pressed — кнопку миші ще не відпустили. */
  carry(kind: Thing | null, pressed = false): void {
    const { carried } = this.#state;
    if (kind || carried) this.#change({ carried: kind && { kind, pressed }, adding: false });
  }

  /** Поставити на сцену те, що несли, й вибрати його. */
  async put(kind: Thing, { x, y }: { readonly x: number; readonly y: number }): Promise<void> {
    this.carry(null);
    const reply = await this.send(
      isAircraft(kind) ? { type: "add_aircraft", kind, x, y } : { type: "add_obstacle", kind, x, y },
    );
    if (reply?.created) this.select(reply.created);
  }

  /** Те саме посеред екрана: для тих, хто працює з клавіатури. */
  async putInMiddle(kind: Thing): Promise<void> {
    await this.put(kind, this.#helm?.middle() ?? { x: 0, y: 0 });
  }

  /** Почати чи закінчити ставити точки маршруту. */
  addPoints(adding: boolean): void {
    this.#change({ adding, carried: null });
  }

  /** Нова точка маршруту. Без номера вона остання. Висота без вказаної — як у попередньої. */
  async addPoint(at: Omit<Stop, "altitude"> & Partial<Stop>, number?: number): Promise<void> {
    const { selected } = this.#state;
    if (!selected) return;
    await this.#inTurn(selected, async (aircraft) => {
      const stops = stopsOf(aircraft);
      const point = number ?? stops.length;
      const altitude = at.altitude ?? stops[point - 1]?.altitude ?? aircraft.start.altitude;
      const place = { x: Math.round(at.x), y: Math.round(at.y), altitude };
      const reply = await this.send({ type: "set_route", id: selected, route: inserted(aircraft, point, place) });
      if (reply && !reply.refused && this.#state.selected === selected) this.#change({ point });
    });
  }

  async addPointInMiddle(): Promise<void> {
    await this.addPoint(this.#helm?.middle() ?? { x: 0, y: 0 });
  }

  /** Маршрут, який тягнули мишею. Якщо сцену тим часом змінили, скажімо скасували правку, старий маршрут її стер би. */
  async replaceRoute(
    id: string,
    before: Aircraft["route"] | undefined,
    route: Aircraft["route"],
  ): Promise<Reply | null> {
    return this.#inTurn(id, async (now) => (now.route === before ? this.send({ type: "set_route", id, route }) : null));
  }

  /** Змінити точку вибраного апарата. Про відмову каже той, хто питав. */
  async changePoint(point: number, change: PointChange): Promise<Reply | null> {
    const { selected } = this.#state;
    return selected ? this.#inTurn(selected, (aircraft) => this.ask(changing(aircraft, point, change))) : null;
  }

  async removePoint(point: number): Promise<void> {
    const { selected } = this.#state;
    const unwanted = selected && this.#aircraftBy(selected)?.route[point - 1];
    if (!unwanted) return;
    await this.#inTurn(selected, async (aircraft) => {
      const { x, y } = aircraft.route[point - 1] ?? {};
      if (x !== unwanted.x || y !== unwanted.y) return; // Delete натиснули двічі поспіль: цієї точки вже немає
      await this.send({ type: "set_route", id: selected, route: without(aircraft, point) });
      if (this.#state.selected === selected) this.#change({ point: point - 1 });
    });
  }

  paint(pictures: PageState["pictures"]): void {
    this.#change({ pictures });
  }

  /** Перемотка, доки тягнуть повзунок: наступну мить просимо, коли показано попередню, інакше черга росте. */
  async rewind(time: number): Promise<void> {
    const waiting = this.#rewindTo !== null;
    this.#rewindTo = time;
    if (waiting) return;
    while (this.#rewindTo !== null) {
      const next: number = this.#rewindTo;
      await this.send({ type: "rewind", time: next });
      if (this.#rewindTo === next) this.#rewindTo = null;
    }
  }

  select(id: string | null, point = 0): void {
    const { selected, adding } = this.#state;
    this.#change({ selected: id, point, adding: adding && id === selected });
  }

  hold(id: string | null): void {
    if (this.#state.held !== id) this.#change({ held: id });
  }

  /** Панелі просять камеру, а рухає її сцена. */
  look(wish: CameraWish): void {
    this.#helm?.look(wish);
  }

  /** Сцена бере камеру на себе. Повертає, як її віддати. */
  steers(helm: Helm): () => void {
    this.#helm = helm;
    return () => {
      this.#helm = null;
    };
  }

  /** Панелі кажуть, скільки місця лишили сцені. */
  cover(covered: Covered): void {
    const { covered: before } = this.#state;
    const sides = ["left", "top", "right", "bottom"] as const;
    const same = sides.every((one) => before[one] === covered[one] && before.island?.[one] === covered.island?.[one]);
    if (!same) this.#change({ covered });
  }

  /** Сцена каже, чи вже видно карту. */
  mapIs(map: MapNow | null): void {
    this.#change({ map });
  }

  /** Сцена каже, куди зараз дивиться камера. */
  cameraIs(mode: CameraMode, course: number): void {
    const { camera } = this.#state;
    const rounded = Math.round(course) % 360;
    if (camera.mode !== mode || camera.course !== rounded) this.#change({ camera: { mode, course: rounded } });
  }

  readonly receive = (news: News): void => {
    switch (news.type) {
      case "hello":
        this.#change({ version: news.version });
        if (news.contract !== CONTRACT_VERSION) this.#change({ problem: "other_version" });
        break;
      case "settings":
        this.#change({ settings: news });
        break;
      case "cities":
        this.#change({ cities: news.cities });
        break;
      case "found":
        this.#change({ found: news });
        break;
      case "download":
        if (news.stage || news.problem) this.#change({ download: news });
        else this.#loaded(news);
        break;
      case "project": {
        this.#fresh = this.#state.project?.scene !== news.scene;
        const start = { selected: null, point: 0, held: null, carried: null, adding: false };
        this.#change({ project: news, ...(this.#fresh ? start : {}) });
        break;
      }
      case "leaving":
        this.#change({ asking: { type: "leave" } });
        break;
      case "scene": {
        const { aircraft, obstacles } = news.scenario;
        const mode = aircraft.length || obstacles.length ? "fly" : "edit"; // у порожній сцені дивитися нема на що
        this.#change({ scene: news, ...this.#stillThere(news), ...(this.#fresh ? { mode } : {}) });
        if (this.#fresh) this.look("whole");
        this.#fresh = false;
        break;
      }
      case "routes":
        this.#change({ routes: news.routes });
        break;
      case "threats":
        this.#change({ threats: news.threats });
        break;
      case "suggestions":
        this.#change({ suggestions: news.suggestions });
        break;
      case "events":
        this.#change({ events: news.events });
        break;
      case "frame":
        this.#smooth.add(news, performance.now());
        this.#change({
          frame: news,
          ...(news.state === "flying" ? { mode: "fly", carried: null, adding: false } : {}),
        });
        break;
      case "problem":
        this.#change({ problem: news.code });
        break;
    }
  };

  /** Вибраний об'єкт і його точка, якщо після зміни сцени вони на ній лишилися. */
  #stillThere({ scenario }: Scene): Pick<PageState, "selected" | "point"> {
    const { selected, point } = this.#state;
    const aircraft = scenario.aircraft.find(({ id }) => id === selected);
    if (aircraft) return { selected, point: Math.min(point, aircraft.route.length) };
    return { selected: scenario.obstacles.some(({ id }) => id === selected) ? selected : null, point: 0 };
  }

  #aircraftBy(id: string): Aircraft | null {
    return this.#state.scene?.scenario.aircraft.find((one) => one.id === id) ?? null;
  }

  #change(part: Partial<PageState>): void {
    this.#state = { ...this.#state, ...part };
    for (const listener of this.#listeners) listener();
  }
}

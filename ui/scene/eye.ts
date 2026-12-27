// Звідки дивимося на сцену. Лише арифметика в осях програми: x на схід, y на північ, висота вгору.

export interface Point {
  readonly x: number;
  readonly y: number;
  readonly altitude: number;
}

/** Камера дивиться на точку землі (x, y) з відстані distance. */
export interface Eye {
  readonly x: number;
  readonly y: number;
  readonly distance: number; // метри
  readonly course: number; // куди дивимося, градуси від півночі за годинниковою стрілкою
  readonly pitch: number; // на скільки градусів нижче горизонту, 90 — просто вниз
}

/** Вікно й та його частина, яку не закрили панелі. Усе в точках екрана. */
export interface Screen {
  readonly width: number;
  readonly height: number;
  readonly free: { readonly left: number; readonly top: number; readonly right: number; readonly bottom: number };
}

export interface Pixel {
  readonly x: number;
  readonly y: number;
}

export const FIELD_OF_VIEW = 35; // градуси по вертикалі всього вікна
export const PITCH = { least: 12, usual: 38, most: 89.5 };
export const DISTANCE = { least: 60, most: 150_000 };
const FARTHEST = 4; // за точку землі, далі ніж стільки відстаней камери, не беремося: біля обрію карта стрибала б
const TURN = 0.3; // градусів на одну точку екрана
const NO_MARGIN = { x: 0, y: 0 }; // точок екрана від краю до крайньої точки
const LOWEST = 5; // камера не опускається нижче, метри

const radians = (degrees: number) => (degrees * Math.PI) / 180;
const within = (value: number, { least, most }: { least: number; most: number }) =>
  Math.min(Math.max(value, least), most);

type Vector = readonly [number, number, number];
const dot = (a: Vector, b: Vector) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

/** Куди в просторі дивляться три осі екрана: вперед, праворуч і вгору. */
export function axes({ course, pitch }: Pick<Eye, "course" | "pitch">): { ahead: Vector; right: Vector; up: Vector } {
  const [c, p] = [radians(course), radians(pitch)];
  return {
    ahead: [Math.sin(c) * Math.cos(p), Math.cos(c) * Math.cos(p), -Math.sin(p)],
    right: [Math.cos(c), -Math.sin(c), 0],
    up: [Math.sin(c) * Math.sin(p), Math.cos(c) * Math.sin(p), Math.cos(p)],
  };
}

/** Де стоїть сама камера. */
export function standsAt(eye: Eye): Point {
  const { ahead } = axes(eye);
  return {
    x: eye.x - ahead[0] * eye.distance,
    y: eye.y - ahead[1] * eye.distance,
    altitude: -ahead[2] * eye.distance,
  };
}

/** Скільки точок екрана займає предмет, віддалений на стільки ж, скільки сам завширшки. */
export function focal(screen: Screen): number {
  return screen.height / 2 / Math.tan(radians(FIELD_OF_VIEW / 2));
}

/** Середина вільної частини вікна: туди дивиться камера. */
export function middle({ free }: Screen): Pixel {
  return { x: (free.left + free.right) / 2, y: (free.top + free.bottom) / 2 };
}

/** Те саме місце, але в дозволених межах: не під землею, не догори дриґом і не в космосі. */
export function allowed(eye: Eye): Eye {
  const pitch = within(eye.pitch, PITCH);
  const lowest = LOWEST / Math.sin(radians(pitch));
  return {
    ...eye,
    pitch,
    distance: within(eye.distance, { least: Math.max(DISTANCE.least, lowest), most: DISTANCE.most }),
    course: ((eye.course % 360) + 360) % 360,
  };
}

/**
 * Найближче місце, звідки видно всі точки, якщо дивитися в цей бік.
 *
 * Точку видно, коли вона не далі від середини екрана, ніж дозволяє вільне місце. Для кожного з чотирьох країв це одна
 * нерівність про місце камери, тож шукати перебором не треба.
 */
export function fitAll(
  points: readonly Point[],
  look: Pick<Eye, "course" | "pitch">,
  screen: Screen,
  margin = NO_MARGIN,
): Eye {
  const { ahead, right, up } = axes(look);
  const center = middle(screen);
  const reach = (from: number, to: number, spare: number) => Math.max(to - from - spare, 40) / focal(screen);
  const sides = [
    {
      axis: right,
      plus: reach(center.x, screen.free.right, margin.x),
      minus: reach(screen.free.left, center.x, margin.x),
    },
    {
      axis: up,
      plus: reach(screen.free.top, center.y, margin.y),
      minus: reach(center.y, screen.free.bottom, margin.y),
    },
  ];
  const all = points.map(({ x, y, altitude }): Vector => [x, y, altitude]);
  const found = sides.map(({ axis, plus, minus }) => {
    const most = Math.max(...all.map((point) => dot(point, axis) - plus * dot(point, ahead)));
    const least = Math.max(...all.map((point) => -dot(point, axis) - minus * dot(point, ahead)));
    return { most, least, plus, minus, depth: -(most + least) / (plus + minus) };
  });
  const nearest = Math.min(...all.map((point) => dot(point, ahead)));
  const depth = Math.min(...found.map((one) => one.depth), nearest - DISTANCE.least);
  const [across = 0, along = 0] = found.map(
    ({ most, least, plus, minus }) => (most + plus * depth - least - minus * depth) / 2,
  );
  const camera = [0, 1, 2].map(
    (index) => (ahead[index] ?? 0) * depth + (right[index] ?? 0) * across + (up[index] ?? 0) * along,
  );
  const [x = 0, y = 0, altitude = 0] = camera;
  const distance = Math.max(altitude, LOWEST) / -ahead[2]; // уздовж погляду до землі
  return allowed({ ...look, x: x + ahead[0] * distance, y: y + ahead[1] * distance, distance });
}

const COURSES = Array.from({ length: 24 }, (_, index) => index * 15);
const WORTH_TURNING = 0.15; // повертаємо карту, лише коли сцена від цього стане помітно більшою

/** Те саме, але бік вибираємо самі: з якого сцена найбільша. Лишаємо course, якщо виграш менший за worth. */
export function fitBest(
  points: readonly Point[],
  pitch: number,
  screen: Screen,
  margin = NO_MARGIN,
  { course: kept, worth } = { course: 0, worth: WORTH_TURNING },
): Eye {
  const same = fitAll(points, { course: kept, pitch }, screen, margin);
  const best = COURSES.map((course) => fitAll(points, { course, pitch }, screen, margin)).reduce((one, other) =>
    other.distance < one.distance * 0.999 ? other : one,
  );
  return best.distance < same.distance * (1 - worth) ? best : same;
}

/** Частина шляху від одного погляду до іншого, part від 0 до 1. */
export function between(from: Eye, to: Eye, part: number): Eye {
  const mix = (a: number, b: number, share = part) => a + (b - a) * share;
  const turn = ((to.course - from.course + 540) % 360) - 180;
  const distance = Math.exp(mix(Math.log(from.distance), Math.log(to.distance))); // рівно на око
  // Коли наближаємось, зсув іде разом із відстанню: тоді точка під курсором стоїть на місці
  const closer = to.distance - from.distance;
  const share = Math.abs(closer) > from.distance * 0.001 ? (distance - from.distance) / closer : part;
  return {
    x: mix(from.x, to.x, share),
    y: mix(from.y, to.y, share),
    distance,
    course: (from.course + turn * part + 360) % 360,
    pitch: mix(from.pitch, to.pitch),
  };
}

/** Точка землі під точкою екрана. null — там небо або земля надто далеко. */
export function groundUnder(pixel: Pixel, eye: Eye, screen: Screen, altitude = 0): Point | null {
  const { ahead, right, up } = axes(eye);
  const center = middle(screen);
  const [across, along] = [(pixel.x - center.x) / focal(screen), (center.y - pixel.y) / focal(screen)];
  const ray = [0, 1, 2].map((index) => (ahead[index] ?? 0) + (right[index] ?? 0) * across + (up[index] ?? 0) * along);
  const [x = 0, y = 0, down = 0] = ray;
  const from = standsAt(eye);
  const times = (altitude - from.altitude) / down;
  if (!(down < 0) || times < 0 || times * Math.hypot(x, y) > 2 * DISTANCE.most) return null;
  return { x: from.x + x * times, y: from.y + y * times, altitude };
}

/** Карту взяли в одній точці екрана й потягли в іншу: земля лишається під курсором. */
export function dragged(eye: Eye, from: Pixel, to: Pixel, screen: Screen): Eye {
  const [taken, now] = [near(from, eye, screen), near(to, eye, screen)];
  if (!taken || !now) return eye;
  return allowed({ ...eye, x: eye.x + taken.x - now.x, y: eye.y + taken.y - now.y });
}

/** Стати в times разів далі, але точку землі під курсором лишити на місці. Без курсора наближаємось до середини. */
export function zoomed(eye: Eye, times: number, screen: Screen, cursor?: Pixel): Eye {
  const next = allowed({ ...eye, distance: eye.distance * times });
  const under = cursor && near(cursor, eye, screen);
  if (!under) return next;
  const share = 1 - next.distance / eye.distance;
  return { ...next, x: eye.x + (under.x - eye.x) * share, y: eye.y + (under.y - eye.y) * share };
}

/** Обійти навколо середини екрана: праворуч-ліворуч і вище-нижче. */
export function turned(eye: Eye, dx: number, dy: number): Eye {
  return allowed({ ...eye, course: eye.course + dx * TURN, pitch: eye.pitch + dy * TURN });
}

/** Дивимося в той самий бік на точку неба: вона посередині екрана, за away метрів від камери. */
export function lookingAt({ x, y, altitude }: Point, away: number, look: Pick<Eye, "course" | "pitch">): Eye {
  const { ahead } = axes(look);
  const below = altitude / -ahead[2]; // від точки до землі вздовж погляду
  return { ...look, x: x + ahead[0] * below, y: y + ahead[1] * below, distance: away + below };
}

/** Чи видно всі точки: кожна у вільній частині вікна, не ближче до краю, ніж margin. */
export function seesAll(eye: Eye, points: readonly Point[], screen: Screen, margin = NO_MARGIN): boolean {
  const { ahead, right, up } = axes(eye);
  const from = standsAt(eye);
  const center = middle(screen);
  const { left, top, right: end, bottom } = screen.free;
  return points.every(({ x, y, altitude }) => {
    const way: Vector = [x - from.x, y - from.y, altitude - from.altitude];
    const depth = dot(way, ahead);
    if (depth <= 0) return false;
    const pixel = {
      x: center.x + (dot(way, right) / depth) * focal(screen),
      y: center.y - (dot(way, up) / depth) * focal(screen),
    };
    const across = pixel.x >= left + margin.x && pixel.x <= end - margin.x;
    return across && pixel.y >= top + margin.y && pixel.y <= bottom - margin.y;
  });
}

/** Те саме, але біля обрію — null: там одна точка екрана — це кілометри. */
export function near(pixel: Pixel, eye: Eye, screen: Screen, altitude = 0): Point | null {
  const found = groundUnder(pixel, eye, screen, altitude);
  return found && Math.hypot(found.x - eye.x, found.y - eye.y) < eye.distance * FARTHEST ? found : null;
}

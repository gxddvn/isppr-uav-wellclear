// Створено з Python: uv run python -m omyn.contract. Руками не правити.

export const CONTRACT_VERSION = 1;
export const STEP_S = 0.05;
export const FORECAST_S = 90;
export const RATES = [0.5, 1, 2, 4, 8] as const;

export const SAFE = {
  quadcopter: { well_clear: { radius: 30, height: 15 }, nmac: { radius: 15, height: 4.6 } },
  fpv: { well_clear: { radius: 30, height: 15 }, nmac: { radius: 15, height: 4.6 } },
  wing: { well_clear: { radius: 30, height: 15 }, nmac: { radius: 15, height: 4.6 } },
  plane: { well_clear: { radius: 610, height: 76 }, nmac: { radius: 152, height: 30 } },
  helicopter: { well_clear: { radius: 610, height: 76 }, nmac: { radius: 152, height: 30 } },
  obstacle: { well_clear: { radius: 30, height: 15 }, nmac: { radius: 15, height: 4.6 } },
} as const;

export const DEMOS: readonly Demo[] = ["head_on", "overtaking", "crossing", "dense", "tower"];
export const CANNOT_HOVER: readonly Kind[] = ["wing", "plane"];
export const NEW_ALTITUDE = { quadcopter: 60, fpv: 60, wing: 60, plane: 300, helicopter: 150 } as const;
export const NEW_SIZE = { tower: { top: 100, radius: 5 }, mast: { top: 60, radius: 2 }, crane: { top: 90, radius: 40 }, zone: { top: 170, radius: 250 }, cylinder: { top: 80, radius: 20 }, sphere: { top: 40, radius: 20 } } as const;
export const HIGHEST = 10000;
export const WIDEST = 20000;

export type Action = "keep" | "climb" | "descend" | "left" | "right" | "slower" | "faster" | "hover";

export interface AddAircraft {
  readonly kind: Kind;
  readonly x: number;
  readonly y: number;
  readonly altitude?: number | null;
  readonly course?: number;
  readonly speed?: number | null;
  readonly type: "add_aircraft";
}

export interface AddObstacle {
  readonly kind: ObstacleKind;
  readonly x: number;
  readonly y: number;
  readonly type: "add_obstacle";
}

export interface Aircraft {
  readonly id: string;
  readonly kind: Kind;
  readonly number: number;
  readonly start: Place;
  readonly speed: number;
  readonly route: readonly Waypoint[];
  readonly at_end: AtEnd;
  readonly name: string | null;
}

export interface AircraftNow {
  readonly id: string;
  readonly x: number;
  readonly y: number;
  readonly altitude: number;
  readonly min_altitude: number;
  readonly course: number;
  readonly speed: number;
  readonly level: Level;
}

export interface Apart {
  readonly horizontal: number;
  readonly vertical: number;
  readonly distance: number;
}

export type AtEnd = "hover" | "repeat" | "back" | "ahead";

export type By = "operator" | "program";

export interface CancelDownload {
  readonly type: "cancel_download";
}

export interface ChangeAircraft {
  readonly id: string;
  readonly speed?: number | null;
  readonly at_end?: AtEnd | null;
  readonly name?: string | null;
  readonly type: "change_aircraft";
}

export interface ChangeObstacle {
  readonly id: string;
  readonly x?: number | null;
  readonly y?: number | null;
  readonly bottom?: number | null;
  readonly top?: number | null;
  readonly radius?: number | null;
  readonly name?: string | null;
  readonly type: "change_obstacle";
}

export interface ChangeSettings {
  readonly language?: Language | null;
  readonly theme?: Theme | null;
  readonly control?: Control | null;
  readonly type: "change_settings";
}

export interface CitiesFound {
  readonly text: string;
  readonly places: readonly FoundCity[];
  readonly problem: CityProblem | null;
  readonly type: "found";
}

export interface CitiesNow {
  readonly cities: readonly ReadyCity[];
  readonly type: "cities";
}

export interface City {
  readonly id: string;
  readonly name: string;
  readonly center: readonly [number, number];
}

export type CityProblem = "no_internet" | "service_busy" | "service_failed" | "not_found" | "too_little" | "too_big" | "cannot_write";

export type Control = "advise" | "act";

export interface Copy {
  readonly id: string;
  readonly type: "copy";
}

export type Criterion = "wald" | "savage" | "hurwicz" | "laplace";

export interface Decline {
  readonly id: string;
  readonly type: "decline";
}

export type Demo = "head_on" | "overtaking" | "crossing" | "dense" | "tower";

export type DeskRefusal = "city_in_use" | "no_such_city" | "unsaved" | "not_chosen";

export interface DistrictName {
  readonly id: string;
  readonly name: string;
  readonly name_en: string | null;
}

export interface Download {
  readonly id: string;
  readonly name: string;
  readonly stage: Stage | null;
  readonly megabytes: number;
  readonly share: number | null;
  readonly problem: CityProblem | null;
  readonly type: "download";
}

export interface DownloadCity {
  readonly id: string;
  readonly type: "download_city";
}

export interface Event {
  readonly time: number;
  readonly code: EventCode;
  readonly one: string;
  readonly other: string | null;
  readonly level: Level | null;
  readonly maneuver: Maneuver | null;
  readonly by: By | null;
}

export type EventCode = "threat" | "clear" | "maneuver" | "return" | "decline";

export interface Events {
  readonly events: readonly Event[];
  readonly type: "events";
}

export type FaultCode = "bad_place" | "bad_altitude" | "bad_speed" | "bad_size" | "cannot_hover" | "same_id" | "too_many";

export interface FindCity {
  readonly text: string;
  readonly type: "find_city";
}

export interface Floor {
  readonly time: number;
  readonly altitude: number;
}

export interface Follow {
  readonly id: string;
  readonly action: Action;
  readonly amount?: number;
  readonly speed?: number | null;
  readonly type: "follow";
}

export interface FoundCity {
  readonly id: string;
  readonly name: string;
  readonly region: string;
}

export interface Frame {
  readonly time: number;
  readonly state: State;
  readonly rate: number;
  readonly since: number;
  readonly till: number;
  readonly aircraft: readonly AircraftNow[];
  readonly type: "frame";
}

export interface Hello {
  readonly version: string;
  readonly contract: number;
  readonly type: "hello";
}

export type Kind = "quadcopter" | "fpv" | "wing" | "plane" | "helicopter";

export type Language = "uk" | "en";

export interface Leave {
  readonly lose?: boolean;
  readonly type: "leave";
}

export interface Leaving {
  readonly type: "leaving";
}

export type Level = "calm" | "warning" | "danger" | "violation" | "critical";

export interface Maneuver {
  readonly action: Action;
  readonly amount: number;
  readonly speed: number | null;
}

export type Meeting = "head_on" | "overtaking" | "crossing" | "obstacle" | "zone";

export interface MoveAircraft {
  readonly id: string;
  readonly x?: number | null;
  readonly y?: number | null;
  readonly altitude?: number | null;
  readonly course?: number | null;
  readonly type: "move_aircraft";
}

export interface Nearby {
  readonly obstacle: string;
  readonly time: number;
  readonly distance: number;
  readonly away: number;
}

export interface NewScene {
  readonly city?: string | null;
  readonly lose?: boolean;
  readonly type: "new_scene";
}

export interface Obstacle {
  readonly id: string;
  readonly kind: ObstacleKind;
  readonly number: number;
  readonly x: number;
  readonly y: number;
  readonly top: number;
  readonly radius: number;
  readonly bottom: number;
  readonly name: string | null;
}

export type ObstacleKind = "tower" | "mast" | "crane" | "zone" | "cylinder" | "sphere";

export interface Open {
  readonly type: "open";
}

export interface OpenDemo {
  readonly demo: Demo;
  readonly lose?: boolean;
  readonly type: "open_demo";
}

export interface OpenFile {
  readonly lose?: boolean;
  readonly type: "open_file";
}

export interface OpenOutside {
  readonly what: Outside;
  readonly type: "open_outside";
}

export interface Option {
  readonly maneuver: Maneuver;
  readonly score: number;
  readonly safe: boolean;
  readonly other: string | null;
  readonly closest: Apart | null;
}

export type Outside = "licenses" | "code";

export interface Passing {
  readonly point: number;
  readonly time: number;
}

export interface PathPoint {
  readonly time: number;
  readonly distance: number;
  readonly x: number;
  readonly y: number;
  readonly altitude: number;
}

export interface Pause {
  readonly type: "pause";
}

export interface Place {
  readonly x: number;
  readonly y: number;
  readonly altitude: number;
  readonly course: number;
}

export interface Problem {
  readonly code: ProblemCode;
  readonly type: "problem";
}

export type ProblemCode = "bad_message" | "internal";

export interface ProjectNow {
  readonly name: string | null;
  readonly scene: number;
  readonly districts: readonly DistrictName[];
  readonly demo: Demo | null;
  readonly type: "project";
}

export type ProjectProblem = "cannot_read" | "cannot_write" | "not_a_project" | "newer_program" | "damaged";

export interface ReadyCity {
  readonly id: string;
  readonly name: string;
  readonly name_en: string | null;
  readonly region: string;
  readonly megabytes: number;
  readonly shipped: boolean;
}

export interface Reason {
  readonly code: ReasonCode;
  readonly value: number;
  readonly weight: number;
}

export type ReasonCode = "time" | "horizontal" | "vertical" | "closing";

export interface Redo {
  readonly type: "redo";
}

export type Refusal = "already_flying" | "not_flying" | "pause_first" | "no_such_object" | "no_such_moment" | "no_such_rate" | "no_advice" | "cannot_maneuver" | "nothing_to_undo" | "nothing_to_redo";

export interface Remove {
  readonly id: string;
  readonly type: "remove";
}

export interface RemoveCity {
  readonly id: string;
  readonly type: "remove_city";
}

export interface Reply {
  readonly number: number;
  readonly refused: Refusal | FaultCode | DeskRefusal | ProjectProblem | ProblemCode | null;
  readonly least: number | null;
  readonly most: number | null;
  readonly created: string | null;
  readonly type: "reply";
}

export interface Rewind {
  readonly time: number;
  readonly type: "rewind";
}

export interface Route {
  readonly aircraft: string;
  readonly points: readonly PathPoint[];
  readonly floor: readonly Floor[];
  readonly passed: readonly Passing[];
  readonly nearby: readonly Nearby[];
  readonly ends: number | null;
  readonly length: number | null;
}

export interface Routes {
  readonly routes: readonly Route[];
  readonly type: "routes";
}

export type Rule = "head_on" | "overtake" | "give_way_right" | "give_way_left";

export interface SaveFile {
  readonly elsewhere?: boolean;
  readonly type: "save_file";
}

export interface Scenario {
  readonly aircraft: readonly Aircraft[];
  readonly obstacles: readonly Obstacle[];
  readonly city: City | null;
  readonly min_altitude: number;
  readonly districts: Readonly<Record<string, number>>;
  readonly control: Control;
}

export interface Scene {
  readonly scenario: Scenario;
  readonly can_undo: boolean;
  readonly can_redo: boolean;
  readonly unsaved: boolean;
  readonly type: "scene";
}

export interface SetControl {
  readonly control: Control;
  readonly type: "set_control";
}

export interface SetMinAltitude {
  readonly district?: string | null;
  readonly altitude?: number | null;
  readonly type: "set_min_altitude";
}

export interface SetRate {
  readonly rate: number;
  readonly type: "set_rate";
}

export interface SetRoute {
  readonly id: string;
  readonly route: readonly Waypoint[];
  readonly type: "set_route";
}

export interface SettingsNow {
  readonly language: Language;
  readonly theme: Theme;
  readonly control: Control;
  readonly type: "settings";
}

export type Stage = "ask" | "load" | "prepare";

export interface Start {
  readonly type: "start";
}

export type State = "stopped" | "flying" | "paused";

export interface Step {
  readonly type: "step";
}

export interface Stop {
  readonly type: "stop";
}

export interface Suggestion {
  readonly id: string;
  readonly criterion: Criterion;
  readonly risk: number;
  readonly options: readonly Option[];
  readonly path: readonly (readonly [number, number, number])[];
  readonly since: number;
  readonly act_at: number | null;
  readonly rule: Rule | null;
}

export interface Suggestions {
  readonly suggestions: readonly Suggestion[];
  readonly type: "suggestions";
}

export type Theme = "light" | "blue";

export interface Threat {
  readonly one: string;
  readonly other: string;
  readonly level: Level;
  readonly meeting: Meeting;
  readonly now: Apart;
  readonly closest: Apart;
  readonly closest_in: number;
  readonly x: number;
  readonly y: number;
  readonly altitude: number;
  readonly violation_in: number | null;
  readonly nmac_in: number | null;
  readonly risk: number;
  readonly reasons: readonly Reason[];
}

export interface Threats {
  readonly threats: readonly Threat[];
  readonly risk: number;
  readonly type: "threats";
}

export interface Undo {
  readonly type: "undo";
}

export interface Waypoint {
  readonly x: number;
  readonly y: number;
  readonly altitude: number;
  readonly speed: number | null;
}

export type PageMessage = {
  readonly number: number;
  readonly command: Open | ChangeSettings | FindCity | DownloadCity | CancelDownload | RemoveCity | NewScene | OpenDemo | OpenFile | SaveFile | OpenOutside | Leave | Start | Pause | Stop | Step | SetRate | Rewind | Follow | Decline | AddAircraft | AddObstacle | MoveAircraft | ChangeAircraft | SetRoute | ChangeObstacle | Copy | Remove | SetMinAltitude | SetControl | Undo | Redo;
};

export type Command = Open | ChangeSettings | FindCity | DownloadCity | CancelDownload | RemoveCity | NewScene | OpenDemo | OpenFile | SaveFile | OpenOutside | Leave | Start | Pause | Stop | Step | SetRate | Rewind | Follow | Decline | AddAircraft | AddObstacle | MoveAircraft | ChangeAircraft | SetRoute | ChangeObstacle | Copy | Remove | SetMinAltitude | SetControl | Undo | Redo;

export type ProgramMessage = Hello | SettingsNow | CitiesNow | CitiesFound | Download | ProjectNow | Leaving | Scene | Routes | Threats | Suggestions | Events | Frame | Reply | Problem;

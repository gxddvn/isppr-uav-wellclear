// Створено з Python: uv run python -m omyn.contract. Руками не правити.

export const CONTRACT_VERSION = 1;
export const STEP_S = 0.05;

export interface Aircraft {
  readonly id: string;
  readonly kind: Kind;
  readonly number: number;
  readonly start: Place;
  readonly speed: number;
  readonly route: readonly Waypoint[];
  readonly at_end: AtEnd;
  readonly name: string | null;
  readonly turn_rate: number;
}

export interface AircraftNow {
  readonly id: string;
  readonly x: number;
  readonly y: number;
  readonly altitude: number;
  readonly course: number;
  readonly speed: number;
}

export type AtEnd = "hover" | "repeat" | "back" | "ahead";

export interface Frame {
  readonly time: number;
  readonly state: State;
  readonly aircraft: readonly AircraftNow[];
  readonly type: "frame";
}

export interface Hello {
  readonly contract: number;
  readonly type: "hello";
}

export type Kind = "quadcopter" | "fpv" | "wing" | "plane" | "helicopter";

export interface Mark {
  readonly aircraft: string;
  readonly type: "mark";
}

export interface Marked {
  readonly aircraft: string;
  readonly time: number;
  readonly type: "marked";
}

export interface Open {
  readonly type: "open";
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

export type Refusal = "already_flying" | "not_flying" | "no_such_aircraft";

export interface Reply {
  readonly number: number;
  readonly refused: Refusal | ProblemCode | null;
  readonly type: "reply";
}

export interface Scene {
  readonly aircraft: readonly Aircraft[];
  readonly type: "scene";
}

export interface Start {
  readonly type: "start";
}

export type State = "stopped" | "flying" | "paused";

export interface Stop {
  readonly type: "stop";
}

export interface Waypoint {
  readonly x: number;
  readonly y: number;
  readonly altitude: number;
  readonly speed: number | null;
}

export type PageMessage = {
  readonly number: number;
  readonly command: Open | Start | Pause | Stop | Mark;
};

export type Command = Open | Start | Pause | Stop | Mark;

export type ProgramMessage = Hello | Scene | Frame | Marked | Reply | Problem;

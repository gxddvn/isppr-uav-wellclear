import type { ButtonHTMLAttributes, KeyboardEvent, ReactNode } from "react";
import { Icon, type IconName } from "./icons";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  readonly icon?: IconName;
  readonly look?: "main" | "quiet";
  readonly turn?: number; // поворот значка, градуси за годинниковою стрілкою
  readonly hint?: string; // що робить кнопка, на якій лише значок
}

export function Button({ icon, turn, look, hint, children, className = "", ...rest }: ButtonProps) {
  const classes = [look, children ? null : "only-icon", className].filter(Boolean).join(" ");
  return (
    <button
      type="button"
      className={classes || undefined}
      title={hint}
      aria-label={hint}
      onKeyDown={onceHeld}
      {...rest}
    >
      {icon && <Icon name={icon} turn={turn} />}
      {children}
    </button>
  );
}

/** Затиснутий Enter натискав би кнопку знову й знову, а кожне натискання — це команда. */
function onceHeld(key: KeyboardEvent): void {
  if (key.repeat && key.key === "Enter") key.preventDefault();
}

interface SegmentsProps<Value extends string> {
  readonly name: string;
  readonly label: string;
  readonly value: Value;
  readonly options: readonly (readonly [Value, string])[];
  readonly onChange: (value: Value) => void;
}

/** Один вибір з кількох, усі варіанти на очах. */
export function Segments<Value extends string>({ name, label, value, options, onChange }: SegmentsProps<Value>) {
  return (
    <fieldset className="segments" aria-label={label}>
      {options.map(([option, words]) => (
        <label key={option}>
          <input type="radio" name={name} checked={option === value} onChange={() => onChange(option)} />
          {words}
        </label>
      ))}
    </fieldset>
  );
}

type Level = "calm" | "warning" | "danger" | "violation" | "critical";

/** Рівень тривоги: колір, значок своєї форми й слово. */
export function LevelMark({ level, filled, children }: { level: Level; filled?: boolean; children: ReactNode }) {
  return (
    <span className={`level ${level}${filled ? " filled" : ""}`}>
      <Icon name={level} />
      {children}
    </span>
  );
}

import { type ButtonHTMLAttributes, type KeyboardEvent, type ReactNode, useState } from "react";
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

interface NumberFieldProps {
  readonly label: string;
  readonly name: string;
  readonly unit: string;
  readonly value: number | null; // null — своєї немає, діє та, що в placeholder
  readonly placeholder?: string | undefined;
  readonly quiet?: boolean; // підпис уже є поруч, тут він лише для читача екрана
  readonly step?: number | undefined; // на скільки міняють стрілки вгору й униз
  /** Каже, чому число не підійшло. null — підійшло. Вписали не число — отримає NaN. */
  readonly onCommit: (value: number) => Promise<string | null>;
  readonly onClear?: () => Promise<string | null>;
}

/** Число, яке можна вписати. Enter або вихід із поля — готово, Esc — як було. */
export function NumberField(props: NumberFieldProps) {
  const { label, name, unit, value, placeholder, quiet, step = 1, onCommit, onClear } = props;
  const [typed, setTyped] = useState<string | null>(null); // null — ніхто не пише
  const [wrong, setWrong] = useState<string | null>(null);
  const known = value === null ? "" : written(value);
  const shown = typed ?? known;
  const commit = async (text: string) => {
    if (text.trim() === known) {
      setTyped(null);
      setWrong(null);
      return;
    }
    const number = Number(text.trim().replace(",", "."));
    const refused = text.trim() === "" ? await (onClear?.() ?? null) : await onCommit(number);
    setWrong(refused);
    if (refused === null) setTyped(null);
  };
  const press = (key: KeyboardEvent<HTMLInputElement>) => {
    const by = { ArrowUp: step, ArrowDown: -step }[key.key];
    if (by) {
      key.preventDefault();
      const from = Number(shown.replace(",", ".") || placeholder?.replace(",", "."));
      if (Number.isFinite(from)) commit(written(Math.round((from + by) / step) * step));
    }
    if (key.key === "Enter") {
      const field = key.currentTarget;
      commit(shown).then(() => field.select()); // наступне число пишуть поверх цього
    }
    if (key.key === "Escape") {
      setTyped(null);
      setWrong(null);
    }
  };
  return (
    <label className={quiet ? "number-field quiet" : "number-field"}>
      {!quiet && <span>{label}</span>}
      <input
        aria-label={quiet ? label : undefined}
        inputMode="decimal"
        name={name}
        value={shown}
        placeholder={placeholder}
        aria-invalid={wrong !== null}
        onFocus={({ target }) => target.select()}
        onChange={({ target }) => setTyped(target.value)}
        onBlur={() => typed !== null && commit(typed)}
        onKeyDown={press}
      />
      <span className="muted">{unit}</span>
      {wrong !== null && <small role="alert">{wrong}</small>}
    </label>
  );
}

/** Число мовою сторінки, без зайвих знаків. */
function written(value: number): string {
  return value.toLocaleString(document.documentElement.lang, { maximumFractionDigits: 1, useGrouping: false });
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

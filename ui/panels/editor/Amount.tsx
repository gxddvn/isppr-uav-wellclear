import type { Reply } from "../../state";
import { KMH, plain, type TextKey, text } from "../../texts";
import { NumberField } from "../../theme";

const UNITS = { m: 1, kmh: KMH, deg: 1 } as const; // скільки таких одиниць у метрах, м/с або градусах

interface AmountProps {
  readonly name: TextKey;
  readonly label?: string; // коли назва не з наших слів, а з карти
  readonly unit: keyof typeof UNITS;
  readonly value: number;
  readonly step?: number;
  readonly onCommit: (value: number) => Promise<Reply | null>;
}

/** Число зі сцени в одиницях, звичних людині. Відмову програми поле показує під собою разом із межами. */
export function Amount({ name, label, unit, value, step, onCommit }: AmountProps) {
  const times = UNITS[unit];
  return (
    <NumberField
      label={label ?? text(name)}
      name={name}
      unit={text(unit)}
      value={value * times}
      step={step}
      onCommit={async (typed) => refusal(await onCommit(typed / times), times, unit)}
    />
  );
}

export function refusal(reply: Reply | null, times: number, unit: TextKey): string | null {
  if (!reply?.refused) return null;
  const { refused, least, most } = reply;
  if (least === null || most === null) return text(refused);
  return text("from_to", {
    least: plain(Math.ceil(least * times)),
    most: plain(Math.floor(most * times)),
    unit: text(unit),
  });
}

import type { Reply } from "../../state";
import { KMH, plain, type TextKey, text } from "../../texts";
import { NumberField } from "../../theme";

const UNITS = { m: 1, kmh: KMH, deg: 1 } as const; // скільки таких одиниць у метрах, м/с або градусах

interface AmountProps {
  readonly name: TextKey;
  readonly label?: string; // коли назва не з наших слів, а з карти
  readonly unit: keyof typeof UNITS;
  readonly value: number | null;
  readonly usual?: number; // яке діє, коли свого немає
  readonly quiet?: boolean;
  readonly step?: number;
  readonly onCommit: (value: number) => Promise<Reply | null>;
  readonly onClear?: () => Promise<Reply | null>;
}

/** Число зі сцени в одиницях, звичних людині. Відмову програми поле показує під собою разом із межами. */
export function Amount(props: AmountProps) {
  const { name, label, unit, value, usual, quiet, step, onCommit, onClear } = props;
  const times = UNITS[unit];
  return (
    <NumberField
      label={label ?? text(name)}
      name={name}
      unit={text(unit)}
      value={value === null ? null : value * times}
      placeholder={usual === undefined ? undefined : plain(usual * times)}
      quiet={quiet ?? false}
      step={step}
      onCommit={async (typed) =>
        Number.isFinite(typed) ? refusal(await onCommit(typed / times), times, unit) : text("not_a_number")
      }
      {...(onClear ? { onClear: async () => refusal(await onClear(), times, unit) } : {})}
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

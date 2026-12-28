import { usePageState } from "../state";
import { text } from "../texts";
import { LevelMark } from "../theme";

/** Чи все спокійно: рівень найгіршої загрози. */
export function LevelNow() {
  const level = usePageState().threats[0]?.level ?? "calm"; // найгірша завжди перша
  return (
    <LevelMark level={level} filled={level !== "calm"}>
      {text(level)}
    </LevelMark>
  );
}

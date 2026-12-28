// Значки намальовано для цієї програми: сітка 24 × 24, лінія без заливки.

const paths = {
  play: "M7 4.5v15l12-7.5z",
  pause: "M8 5v14M16 5v14",
  stop: "M6 6h12v12H6z",
  step: "M5 5v14l9-7zM18 5v14",
  again: "M5 12a7 7 0 1 0 2.3-5.2L5 9M5 4v5h5",
  undo: "M4 9h10a5.5 5.5 0 0 1 0 11h-3M4 9l4.5-4.5M4 9l4.5 4.5",
  redo: "M20 9H10a5.5 5.5 0 0 0 0 11h3M20 9l-4.5-4.5M20 9l-4.5 4.5",
  // маневри
  keep: "M4 12h15M14 7l5 5-5 5",
  climb: "M12 20V5M6 11l6-6 6 6",
  descend: "M12 4v15M6 13l6 6 6-6",
  left: "M18 20v-6a5 5 0 0 0-5-5H5M9.5 4.5L5 9l4.5 4.5",
  right: "M6 20v-6a5 5 0 0 1 5-5h8M14.5 4.5L19 9l-4.5 4.5",
  slower: "M12 6l-6 6 6 6M19 6l-6 6 6 6",
  faster: "M12 6l6 6-6 6M5 6l6 6-6 6",
  hover: "M12 3v5M12 16v5M3 12h5M16 12h5M12 12h.01",
  back: "M4 18h4l8-12h4M16.5 2.5L20 6l-3.5 3.5",
  // рівні тривоги
  calm: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM8 12.2l2.8 2.8L16 9.5",
  warning: "M12 4L2.5 20h19zM12 10v4.5M12 17.2h.01",
  danger: "M12 2.5L21.5 12 12 21.5 2.5 12zM12 7.5v5M12 15.8h.01",
  violation: "M8.3 3h7.4L21 8.3v7.4L15.7 21H8.3L3 15.7V8.3zM12 7.5v5.5M12 16.2h.01",
  critical: "M8.3 3h7.4L21 8.3v7.4L15.7 21H8.3L3 15.7V8.3zM8.8 8.8l6.4 6.4M15.2 8.8l-6.4 6.4",
  // решта
  close: "M6 6l12 12M18 6L6 18",
  plus: "M12 5v14M5 12h14",
  up: "M6 15l6-6 6 6",
  down: "M6 9l6 6 6-6",
  scene: "M3 19V5.5h6.5l2 2.5H21v11z",
  search: "M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM15.5 15.5L20 20",
  layers: "M12 4l9 5-9 5-9-5zM3 14l9 5 9-5",
  settings:
    "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.2 2.2M16.2 16.2l2.2 2.2M18.4 5.6l-2.2 2.2M7.8 16.2l-2.2 2.2",
  whole: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5",
  follow: "M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM12 2v5M12 17v5M2 12h5M17 12h5",
  north: "M12 2.5l4.5 9.5h-9zM7.5 12l4.5 9.5 4.5-9.5",
  copy: "M9 9h11v11H9zM5 15H4V4h11v1",
  remove: "M4 7h16M9 7V4h6v3M6.5 7l1 13h9l1-13M10 11v5M14 11v5",
} as const;

export type IconName = keyof typeof paths;

/** Залиті частини значків. */
const solid: Partial<Record<IconName, string>> = { north: "M12 2.5l4.5 9.5h-9z" };

/** Значок без власного змісту для читача екрана: слово завжди поруч або в title кнопки. */
export function Icon({ name, turn }: { name: IconName; turn?: number | undefined }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <g transform={turn ? `rotate(${turn} 12 12)` : undefined}>
        {solid[name] && <path d={solid[name]} fill="currentColor" />}
        <path d={paths[name]} />
      </g>
    </svg>
  );
}

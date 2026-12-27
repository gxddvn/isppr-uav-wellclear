// Уся дизайн-система на одному екрані, обидві теми: npm run dev, адреса /showcase.html. У програму не входить.

import { type ReactNode, StrictMode, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { applyTheme, Button, Icon, type IconName, LevelMark, Segments, type ThemeName } from "./theme";
import "./showcase.css";

const LEVELS = { calm: "Спокійно", warning: "Увага", danger: "Небезпека", violation: "Порушено", critical: "Критично" };
const ICONS: IconName[] = ["play", "pause", "stop", "step", "undo", "redo", "close", "plus", "up", "down", "search"];
const MORE: IconName[] = [
  "layers",
  "settings",
  "whole",
  "follow",
  "copy",
  "remove",
  "back",
  "keep",
  "climb",
  "descend",
];
const LAST: IconName[] = ["left", "right", "slower", "faster", "hover"];

function Theme({ name, children }: { name: ThemeName; children: ReactNode }) {
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (root.current) applyTheme(root.current, name);
  }, [name]);
  return (
    <div className="theme" ref={root}>
      {children}
    </div>
  );
}

function Everything({ name }: { name: ThemeName }) {
  const [control, setControl] = useState<"advise" | "act">("advise");
  return (
    <Theme name={name}>
      <section className="card">
        <h2>Кнопки</h2>
        <div className="row">
          <Button look="main" icon="play">
            Старт
          </Button>
          <Button icon="stop">Стоп</Button>
          <Button look="quiet">Тиха</Button>
          <Button disabled>Не можна</Button>
          <Button look="main" icon="pause" hint="Пауза" />
          <Button icon="undo" hint="Скасувати" />
        </div>
        <Segments
          name={`control-${name}`}
          label="Хто маневрує"
          value={control}
          options={[
            ["advise", "Лише радить"],
            ["act", "Маневрує сама"],
          ]}
          onChange={setControl}
        />
        <div className="row">
          {[...ICONS, ...MORE, ...LAST].map((icon) => (
            <Icon key={icon} name={icon} />
          ))}
        </div>
      </section>
      <section className="card">
        <h2>Поля й списки</h2>
        <div className="row">
          <input type="text" placeholder="Місто або село" />
          <input inputMode="decimal" size={6} defaultValue="60,5" />
          <input inputMode="decimal" size={6} defaultValue="900" aria-invalid="true" />
          <input inputMode="decimal" size={6} defaultValue="60" disabled />
        </div>
        <div className="row">
          <select defaultValue="1">
            <option value="1">Зависнути</option>
            <option value="2">Повторити</option>
          </select>
          <input type="range" defaultValue={40} />
          <label>
            <input type="checkbox" defaultChecked /> Сітка
          </label>
        </div>
        <div className="menu card">
          <Button icon="copy">Копіювати</Button>
          <Button icon="remove" aria-current="true">
            Видалити
          </Button>
        </div>
      </section>
      <section className="card">
        <h2>Рівні тривоги</h2>
        {Object.entries(LEVELS).map(([level, words]) => (
          <div className="row" key={level}>
            <LevelMark level={level as keyof typeof LEVELS}>{words}</LevelMark>
            <LevelMark level={level as keyof typeof LEVELS} filled>
              {words}
            </LevelMark>
          </div>
        ))}
        <p>
          Порада: <span className="advice">вправо на 30°</span>, розійдуться на <span className="number">117 м</span>
        </p>
        <p className="muted">Другорядний текст і пояснення</p>
      </section>
    </Theme>
  );
}

createRoot(document.getElementById("page") as HTMLElement).render(
  <StrictMode>
    <Everything name="light" />
    <Everything name="blue" />
  </StrictMode>,
);

// Вибір міста: ті, що вже на комп'ютері, і пошук в інтернеті. Вибране місто відкриває порожню сцену.

import { useEffect, useRef, useState } from "react";
import { type Scene, usePageState, useStore } from "../../state";
import { cityName, text } from "../../texts";
import { Popup } from "../Popup";
import "./cities.css";
import { DownloadCard } from "./DownloadCard";

const SHORTEST = 3; // літери: на коротше сервіс знаходить будь-що
const PAUSE_MS = 500; // людина перестала писати — тоді й шукаємо: сервіс безкоштовний, зайвого не питаємо

export function Cities({ city }: { city: Scene["scenario"]["city"] }) {
  const store = useStore();
  const { cities, citiesOpen } = usePageState();
  const here = cities.find(({ id }) => id === city?.id) ?? city;
  return (
    <Popup
      icon="search"
      hint={text("choose_city")}
      label={here ? cityName(here) : text("no_city")}
      className="choose-city"
      from="left"
      control={[citiesOpen, (open) => store.showCities(open)]}
    >
      {() => <Choose />}
    </Popup>
  );
}

function Choose() {
  const store = useStore();
  const { cities, scene, download } = usePageState();
  const [typed, setTyped] = useState("");
  const field = useRef<HTMLInputElement>(null);
  const wanted = typed.trim().replace(/\s+/g, " ");
  const far = wanted.length >= SHORTEST;
  useEffect(() => field.current?.focus(), []);
  useEffect(() => {
    if (!far) return;
    const later = setTimeout(() => store.send({ type: "find_city", text: wanted }), PAUSE_MS);
    return () => clearTimeout(later);
  }, [store, far, wanted]);

  const alike = (name: string | null) => name?.toLocaleLowerCase().includes(wanted.toLocaleLowerCase());
  const saved = cities.filter(({ name, name_en }) => alike(name) || alike(name_en));
  return (
    <>
      <input
        ref={field}
        type="search"
        aria-label={text("city_or_village")}
        placeholder={text("city_or_village")}
        value={typed}
        onChange={({ target }) => setTyped(target.value)}
      />
      {download && <DownloadCard download={download} />}
      {saved.length > 0 && (
        <section>
          <h3>{text("cities_here")}</h3>
          <ul className="places">
            {saved.map((one) => {
              const here = one.id === scene?.scenario.city?.id;
              const word = text(here ? "here_now" : "open_city");
              return (
                <Row key={one.id} {...{ here, word }} name={cityName(one)} region={one.region} id={one.id} ready />
              );
            })}
          </ul>
        </section>
      )}
      {far ? <Found wanted={wanted} /> : <p className="muted hint">{text("find_city_hint")}</p>}
      <p className="muted hint">{text("city_size_hint")}</p>
    </>
  );
}

/** Знайдене в інтернеті, без того, що вже на комп'ютері. */
function Found({ wanted }: { wanted: string }) {
  const { found, cities } = usePageState();
  if (found?.text !== wanted) return <p className="muted">{text("searching")}</p>;
  if (found.problem) return <p role="alert">{text(found.problem)}</p>;
  const places = found.places.filter(({ id }) => !cities.some((city) => city.id === id));
  if (!found.places.length) return <p>{text("nothing_found")}</p>;
  return (
    <ul className="places">
      {places.map(({ id, name, region }) => (
        <Row key={id} {...{ id, name, region }} word={text("load_city")} />
      ))}
    </ul>
  );
}

interface RowProps {
  readonly id: string;
  readonly name: string;
  readonly region: string; // за нею розрізняють місця з однаковою назвою
  readonly word: string; // що станеться
  readonly ready?: boolean; // карта вже є
  readonly here?: boolean; // сцена вже в цьому місті
}

function Row({ id, name, region, word, ready, here }: RowProps) {
  const store = useStore();
  const choose = () => (ready ? store.openCity(id) : store.send({ type: "download_city", id }));
  return (
    <li>
      <button type="button" className="quiet" disabled={here} onClick={choose}>
        <span>
          {name} <small className="muted">{region}</small>
        </span>
        <span className="does">{word}</span>
      </button>
    </li>
  );
}

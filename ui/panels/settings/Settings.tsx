import { useState } from "react";
import { type ReadyCity, usePageState, useStore } from "../../state";
import { cityName, megabytes, text } from "../../texts";
import { Button, Segments } from "../../theme";
import { Popup } from "../Popup";
import "./settings.css";

const LANGUAGES = [
  ["uk", "Українська"], // кожна назва своєю мовою: інакше чужої мови не вимкнути
  ["en", "English"],
] as const;

/** Те, що стосується всієї програми. Що належить одній сцені, те лежить у файлі проєкту. */
export function Settings() {
  const store = useStore();
  const { settings, cities, version } = usePageState();
  if (!settings) return null;
  return (
    <Popup icon="settings" hint={text("settings")} className="settings">
      {() => (
        <>
          <h2>{text("settings")}</h2>
          <div className="setting">
            <span>{text("language")}</span>
            <Segments
              name="language"
              label={text("language")}
              value={settings.language}
              options={LANGUAGES}
              onChange={(language) => store.send({ type: "change_settings", language })}
            />
          </div>
          <div className="setting">
            <span>{text("theme")}</span>
            <Segments
              name="theme"
              label={text("theme")}
              value={settings.theme}
              options={[
                ["light", text("light")],
                ["blue", text("blue")],
              ]}
              onChange={(theme) => store.send({ type: "change_settings", theme })}
            />
          </div>
          <div className="setting">
            <span>{text("new_scene_control")}</span>
            <Segments
              name="new_control"
              label={text("new_scene_control")}
              value={settings.control}
              options={[
                ["advise", text("advise")],
                ["act", text("act")],
              ]}
              onChange={(control) => store.send({ type: "change_settings", control })}
            />
          </div>
          <div className="setting">
            <span>{text("saved_cities")}</span>
            <ul className="cities">
              {cities.map((city) => (
                <City key={city.id} city={city} />
              ))}
            </ul>
          </div>
          <div className="setting about">
            <span>
              Omyn <span className="number">{version}</span>
            </span>
            <p>{text("about")}</p>
            <div>
              <Button onClick={() => store.send({ type: "open_outside", what: "code" })}>{text("code")}</Button>
              <Button onClick={() => store.send({ type: "open_outside", what: "licenses" })}>{text("licenses")}</Button>
            </div>
          </div>
        </>
      )}
    </Popup>
  );
}

function City({ city }: { city: ReadyCity }) {
  const store = useStore();
  const { scene } = usePageState();
  const [sure, setSure] = useState(false); // видалення просить другого кліку: завантажувати місто знову довго
  const here = scene?.scenario.city?.id === city.id;
  if (sure)
    return (
      <li>
        <span>{text("remove_city_question", { city: cityName(city) })}</span>
        <Button onClick={() => store.send({ type: "remove_city", id: city.id })}>{text("remove")}</Button>
        <Button look="quiet" onClick={() => setSure(false)}>
          {text("cancel")}
        </Button>
      </li>
    );
  return (
    <li>
      <span>
        {cityName(city)} <small className="muted">{city.shipped ? text("shipped_city") : city.region}</small>
      </span>
      <span className="number">{megabytes(city.megabytes)}</span>
      {city.shipped ? null : (
        <Button
          look="quiet"
          icon="remove"
          hint={text(here ? "city_in_use" : "remove_city")}
          disabled={here}
          onClick={() => setSure(true)}
        />
      )}
    </li>
  );
}

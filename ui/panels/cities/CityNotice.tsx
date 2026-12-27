import { usePageState, useStore } from "../../state";
import { text } from "../../texts";
import { Button } from "../../theme";
import "./cities.css";
import { DownloadCard } from "./DownloadCard";

/** Коли список міст закрито: як іде завантаження або що карти міста, у якому стоїть сцена, немає. */
export function CityNotice() {
  const store = useStore();
  const { download, citiesOpen, cities, scene } = usePageState();
  const city = scene?.scenario.city;
  if (citiesOpen) return null;
  if (download)
    return (
      <div className="card message notice">
        <DownloadCard download={download} />
      </div>
    );
  if (!city || cities.some(({ id }) => id === city.id)) return null;
  return (
    <div className="card message notice" role="status">
      <p>{text("no_map", { city: city.name })}</p>
      <Button onClick={() => store.send({ type: "download_city", id: city.id })}>{text("load_it")}</Button>
    </div>
  );
}

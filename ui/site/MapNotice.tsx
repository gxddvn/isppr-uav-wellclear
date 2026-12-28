import { usePageState } from "../state";
import { cityName, text } from "../texts";

/** Карта важить більше за все інше: політ уже видно, а вона ще вантажиться. */
export function MapNotice() {
  const { map, scene, cities } = usePageState();
  const city = cities.find(({ id }) => id === map?.city) ?? scene?.scenario.city;
  if (!map || !city || map.stage === "shown") return null;
  if (map.stage === "failed")
    return (
      <p className="card message" role="alert">
        {text("no_map_here")}
      </p>
    );
  const words = text("loading_city", { city: cityName(city) });
  return (
    <div className="card message loading" role="status">
      <p>{words}</p>
      <progress value={map.share ?? undefined} aria-label={words} />
    </div>
  );
}

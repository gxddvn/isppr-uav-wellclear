import { type Download, usePageState, useStore } from "../../state";
import { cityName, megabytes, text } from "../../texts";
import { Button } from "../../theme";

/** Як іде завантаження карти й чим воно скінчилося. */
export function DownloadCard({
  download: { id, name, stage, megabytes: size, share, problem },
}: {
  download: Download;
}) {
  const store = useStore();
  const { cities } = usePageState();
  const city = cityName(cities.find((one) => one.id === id) ?? { name, name_en: null });
  if (problem)
    return (
      <div className="download" role="alert">
        <strong>{text("loading_city", { city })}</strong>
        <p>{text(problem)}</p>
        <div className="actions">
          <Button onClick={() => store.send({ type: "download_city", id })}>{text("again")}</Button>
          <Button look="quiet" onClick={() => store.cancelDownload()}>
            {text("close")}
          </Button>
        </div>
      </div>
    );
  if (!stage)
    return (
      <div className="download" role="status">
        <strong>{text("city_loaded", { city })}</strong>
        <div className="actions">
          <Button look="main" onClick={() => store.cancelDownload().then(() => store.openCity(id))}>
            {text("open_it")}
          </Button>
          <Button look="quiet" onClick={() => store.cancelDownload()}>
            {text("close")}
          </Button>
        </div>
      </div>
    );
  const words = {
    ask: () => text("asking_map"),
    load: () => text("loading_map", { size: megabytes(size) }),
    prepare: () => text("preparing_map", { share: ((share ?? 0) * 100).toFixed(0) }),
  };
  return (
    <div className="download" role="status">
      <strong>{text("loading_city", { city })}</strong>
      <progress value={share ?? undefined} aria-label={text("loading_city", { city })} />
      <p className="muted">{words[stage]()}</p>
      <Button onClick={() => store.cancelDownload()}>{text("cancel")}</Button>
    </div>
  );
}

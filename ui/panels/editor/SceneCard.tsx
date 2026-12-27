import { usePageState } from "../../state";
import { cityName, text } from "../../texts";
import { Amount } from "./Amount";
import { useChange } from "./change";

/** Нічого не вибрано: підказка й найнижча дозволена висота, спільна та окремих районів. */
export function SceneCard() {
  const { scene, project } = usePageState();
  const change = useChange();
  if (!scene) return null;
  const { min_altitude, districts } = scene.scenario;
  const named = (project?.districts ?? [])
    .map((one) => ({ id: one.id, name: cityName(one) }))
    .toSorted((one, other) => one.name.localeCompare(other.name));
  return (
    <section className="card properties" aria-label={text("scene_menu")}>
      <h2>{text("scene_menu")}</h2>
      <p className="muted">{text("choose_something")}</p>
      <div className="numbers">
        <Amount
          name="lowest_altitude"
          unit="m"
          step={5}
          value={min_altitude}
          onCommit={(altitude) => change({ type: "set_min_altitude", altitude })}
        />
      </div>
      {named.length > 0 && (
        <details>
          <summary>{text("districts")}</summary>
          <p className="muted hint">{text("districts_hint")}</p>
          <div className="numbers">
            {named.map(({ id, name }) => (
              <Amount
                key={id}
                name="districts"
                label={name}
                unit="m"
                step={5}
                value={districts[id] ?? null}
                usual={min_altitude}
                onCommit={(altitude) => change({ type: "set_min_altitude", district: id, altitude })}
                onClear={() => change({ type: "set_min_altitude", district: id })}
              />
            ))}
          </div>
        </details>
      )}
    </section>
  );
}

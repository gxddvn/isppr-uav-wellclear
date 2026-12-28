import { connect } from "./link";
import { CityNotice } from "./panels/cities/CityNotice";
import { Decision } from "./panels/decision/Decision";
import { Panels } from "./panels/Panels";
import { TopBar } from "./panels/TopBar";
import { Scene } from "./scene";
import { start } from "./start";
import { Store } from "./state";

await start(
  new Store(),
  <>
    <Scene />
    <Panels bar={<TopBar />} notice={<CityNotice />}>
      <Decision />
    </Panels>
  </>,
  connect,
);

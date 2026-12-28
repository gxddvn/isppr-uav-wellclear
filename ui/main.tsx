import { connect } from "./link";
import { Decision } from "./panels/decision/Decision";
import { Panels } from "./panels/Panels";
import { Scene } from "./scene";
import { start } from "./start";
import { Store } from "./state";

await start(
  new Store(),
  <>
    <Scene />
    <Panels>
      <Decision />
    </Panels>
  </>,
  connect,
);

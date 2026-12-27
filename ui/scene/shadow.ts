// Тінь: та сама фігура, сплющена на землю просто під собою. Так видно, над чим апарат, і вона однаково чітка
// і за сто метрів, і за десять кілометрів, чого звичайні тіні не вміють.

import { EqualStencilFunc, IncrementStencilOp, KeepStencilOp, Mesh, MeshBasicMaterial, type Object3D } from "three";
import { colors } from "../theme";
import { ORDER } from "./backdrop";

const DARKNESS = 0.2;

/** Один на всю сцену. Частини фігури накладаються, а трафарет не дає тіні темнішати вдвічі. */
export function shadowMaterial(): MeshBasicMaterial {
  const material = new MeshBasicMaterial({
    color: colors().ground,
    transparent: true,
    opacity: DARKNESS,
    depthTest: false,
    depthWrite: false,
    fog: false,
  });
  material.stencilWrite = true;
  material.stencilRef = 0;
  material.stencilFunc = EqualStencilFunc;
  material.stencilFail = KeepStencilOp;
  material.stencilZPass = IncrementStencilOp;
  return material;
}

export function shadowOf(model: Object3D, material: MeshBasicMaterial): Object3D {
  const shadow = model.clone();
  shadow.traverse((part) => {
    if (!(part instanceof Mesh)) return;
    part.material = material;
    part.renderOrder = ORDER.shadows;
  });
  return shadow;
}

import type { Mesh, Object3D } from "three";

/** Звільнити пам'ять відеокарти: сама вона не звільняється. */
export function discard(object: Object3D): void {
  object.traverse((part) => {
    const { geometry, material } = part as Partial<Mesh>;
    geometry?.dispose();
    for (const one of [material ?? []].flat()) one.dispose();
  });
}

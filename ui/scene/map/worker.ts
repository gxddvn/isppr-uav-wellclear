// Окремий потік сторінки: доки місто готується, сцена не завмирає.

import { type CityMap, read } from "./city";
import { unpacked } from "./unpacked";

export type Asked = { readonly address: string };
export type Answer = CityMap | { readonly problem: string };

self.onmessage = async ({ data: { address } }: MessageEvent<Asked>) => {
  try {
    const map = read((await unpacked(address)).split("\n"));
    const meshes = [...Object.values(map.areas), ...Object.values(map.lines), map.borders].flat();
    const buffers = meshes.flatMap(({ positions, sides, indices }) =>
      [positions, sides, indices].flatMap((one) => (one ? [one.buffer] : [])),
    );
    self.postMessage(map satisfies Answer, { transfer: buffers }); // без копіювання: це десятки мегабайтів
  } catch (error) {
    self.postMessage({ problem: String(error) } satisfies Answer);
  }
};

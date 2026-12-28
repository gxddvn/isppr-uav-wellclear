// Окремий потік сторінки: доки місто готується, сцена не завмирає.

import { type CityMap, read } from "./city";
import { unpacked } from "./unpacked";

export type Asked = { readonly address: string };
/** share — скільки файлу вже прочитано, від 0 до 1. */
export type Answer = CityMap | { readonly problem: string } | { readonly share: number };

self.onmessage = async ({ data: { address } }: MessageEvent<Asked>) => {
  try {
    const text = await unpacked(address, (share) => self.postMessage({ share } satisfies Answer));
    const map = read(text.split("\n"));
    const meshes = [...Object.values(map.areas), ...Object.values(map.lines), map.borders].flat();
    const buffers = meshes.flatMap(({ positions, sides, indices }) =>
      [positions, sides, indices].flatMap((one) => (one ? [one.buffer] : [])),
    );
    self.postMessage(map satisfies Answer, { transfer: buffers }); // без копіювання: це десятки мегабайтів
  } catch (error) {
    self.postMessage({ problem: String(error) } satisfies Answer);
  }
};

// Окремий потік сторінки: доки місто готується, сцена не завмирає.

import { type CityMap, read } from "./city";

export type Asked = { readonly address: string };
export type Answer = CityMap | { readonly problem: string };

self.onmessage = async ({ data: { address } }: MessageEvent<Asked>) => {
  try {
    const map = read((await load(address)).split("\n"));
    const meshes = [...Object.values(map.areas), ...Object.values(map.lines), map.borders].flat();
    const buffers = meshes.flatMap(({ positions, sides, indices }) =>
      [positions, sides, indices].flatMap((one) => (one ? [one.buffer] : [])),
    );
    self.postMessage(map satisfies Answer, { transfer: buffers }); // без копіювання: це десятки мегабайтів
  } catch (error) {
    self.postMessage({ problem: String(error) } satisfies Answer);
  }
};

async function load(address: string): Promise<string> {
  const file = await fetch(address);
  if (!file.ok || !file.body) throw new Error(`${address}: ${file.status}`);
  if (file.headers.get("Content-Encoding") === "gzip") return file.text(); // npm run dev: браузер уже розпакував
  return new Response(file.body.pipeThrough(new DecompressionStream("gzip"))).text();
}

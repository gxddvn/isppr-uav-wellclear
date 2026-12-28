const EVERY = 0.05; // частіше про те, скільки прочитано, не кажемо

/** Текст стиснутого файлу з цієї адреси. passed — скільки файлу вже прочитано, від 0 до 1, якщо відома його вага. */
export async function unpacked(address: string, passed?: (share: number) => void): Promise<string> {
  const file = await fetch(address);
  if (!file.ok || !file.body) throw new Error(`${address}: ${file.status}`);
  if (file.headers.get("Content-Encoding") === "gzip") return file.text(); // npm run dev: браузер уже розпакував
  const weight = Number(file.headers.get("Content-Length"));
  let [read, said] = [0, 0];
  const counted = new TransformStream<Uint8Array<ArrayBuffer>, Uint8Array<ArrayBuffer>>({
    transform(part, stream) {
      read += part.length;
      const share = Math.min(read / weight, 1);
      if (weight && share >= said + EVERY) {
        said = share;
        passed?.(share);
      }
      stream.enqueue(part);
    },
  });
  return new Response(file.body.pipeThrough(counted).pipeThrough(new DecompressionStream("gzip"))).text();
}

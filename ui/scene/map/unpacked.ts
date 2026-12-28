/** Текст стиснутого файлу з цієї адреси. */
export async function unpacked(address: string): Promise<string> {
  const file = await fetch(address);
  if (!file.ok || !file.body) throw new Error(`${address}: ${file.status}`);
  if (file.headers.get("Content-Encoding") === "gzip") return file.text(); // npm run dev: браузер уже розпакував
  return new Response(file.body.pipeThrough(new DecompressionStream("gzip"))).text();
}

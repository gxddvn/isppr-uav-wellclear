// Відеокарта для сцени: одна на весь час, доки сторінка відкрита.
//
// На Mac драйвер не звільняє програм малювання, навіть видалених: кожна зміна теми чи мови лишала б у пам'яті 2 МБ.
// Тому програми не видаляємо, і нова сцена бере ті, що вже є.

import { type Material, type WebGLProgram, WebGLRenderer } from "three";

let shared: WebGLRenderer | null = null;

export function sharedRenderer(): WebGLRenderer {
  if (shared?.getContext().isContextLost()) {
    shared.dispose();
    shared = null;
  }
  shared ??= new WebGLRenderer({ antialias: true, stencil: true, powerPreference: "high-performance" });
  return shared;
}

/** Звільнити матеріал. Останній зі своєю програмою лишаємо: разом із ним three.js видалив би й програму. */
export function release(material: Material): void {
  const { programs } = (shared?.properties.get(material) ?? {}) as { programs?: Map<string, WebGLProgram> };
  const last = [...(programs?.values() ?? [])].some(({ usedTimes }) => usedTimes === 1);
  if (!last) material.dispose();
}

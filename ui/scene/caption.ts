// Дрібні написи під картою: який завбільшки квадрат сітки й чиї це дані.

import { text } from "../texts";
import type { Screen } from "./eye";
import type { Corners } from "./labels";

const EDGE = 12; // від краю вільного місця, точок екрана

export class Caption {
  readonly #box = document.createElement("div");
  readonly #cell = document.createElement("span");
  #shown = 0;
  #corner = { right: 0, bottom: 0 };
  box: Corners = { left: 0, top: 0, right: 0, bottom: 0 }; // підписи сцени його обходять

  constructor(container: HTMLElement) {
    this.#box.className = "caption";
    this.#cell.className = "number";
    const thanks = document.createElement("span");
    thanks.textContent = text("map_by"); // цього вимагає ліцензія даних карти
    this.#box.append(this.#cell, thanks);
    container.append(this.#box);
  }

  place({ width, height, free }: Screen): void {
    this.#box.style.right = `${width - free.right + EDGE}px`;
    this.#box.style.bottom = `${height - free.bottom + EDGE}px`;
    this.#corner = { right: free.right - EDGE, bottom: free.bottom - EDGE };
    this.#measure();
  }

  /** cell — сторона клітинки, метри. */
  draw(cell: number): void {
    if (cell === this.#shown) return;
    this.#shown = cell;
    const value = cell < 1000 ? text("metres", { value: `${cell}` }) : text("kilometres", { value: `${cell / 1000}` });
    this.#cell.textContent = text("cell", { value });
    this.#measure();
  }

  #measure(): void {
    const { right, bottom } = this.#corner;
    this.box = { left: right - this.#box.offsetWidth, top: bottom - this.#box.offsetHeight, right, bottom };
  }

  dispose(): void {
    this.#box.remove();
  }
}

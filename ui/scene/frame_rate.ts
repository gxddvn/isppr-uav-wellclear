import type { WebGLRenderer } from "three";

/** Лічильник кадрів у кутку. Лише для розробки: npm run dev. */
export class FrameRate {
  readonly #element = document.createElement("div");
  readonly #renderer: WebGLRenderer;
  #since = 0;
  #frames = 0;
  #last = 0;
  #longest = 0;

  constructor(container: HTMLElement, renderer: WebGLRenderer) {
    this.#element.className = "fps number";
    container.append(this.#element);
    this.#renderer = renderer;
  }

  tick(moment: number): void {
    this.#frames += 1;
    this.#longest = Math.max(this.#longest, moment - this.#last);
    this.#last = moment;
    const passed = moment - this.#since;
    if (passed < 1000) return;
    const { calls, triangles } = this.#renderer.info.render;
    const rate = Math.round((this.#frames * 1000) / passed);
    this.#element.textContent = `${rate} к/с, пауза до ${Math.round(this.#longest)} мс, ${calls} викликів, ${Math.round(triangles / 1000)} тис. трикутників`;
    this.#since = moment;
    this.#frames = this.#longest = 0;
  }

  dispose(): void {
    this.#element.remove();
  }
}

// Спільне для сторінки програми й сторінки-прев'ю: вигляд і мова беруться з налаштувань, а решта — зі стану.

import { type ReactNode, StrictMode } from "react";
import { createRoot } from "react-dom/client";
import type { Link, News } from "./link";
import { type Store, StoreContext } from "./state";
import { speak } from "./texts";
import { applyTheme, fontsLoaded } from "./theme";

export async function start(
  store: Store,
  page: ReactNode,
  connect: (listener: (news: News) => void) => Link | Promise<Link>,
): Promise<void> {
  // Раніше за React: коли він почне малювати, слова й кольори вже нові
  store.subscribe(() => {
    const { settings } = store.state();
    if (!settings) return;
    speak(settings.language);
    applyTheme(document.documentElement, settings.theme);
    document.documentElement.lang = settings.language;
  });
  applyTheme(document.documentElement, "light"); // доки не сказано, яка тема вибрана
  await fontsLoaded();
  createRoot(document.getElementById("page") as HTMLElement).render(
    <StrictMode>
      <StoreContext value={store}>{page}</StoreContext>
    </StrictMode>,
  );
  await store.open(await connect(store.receive));
}

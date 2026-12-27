# Як працювати з кодом

## Підготувати середовище

Потрібні [uv](https://docs.astral.sh/uv/) і [Node.js](https://nodejs.org) 22.12 або новіший. Python 3.12 uv поставить сам.

```bash
uv sync
npm --prefix ui ci
git config core.hooksPath .githooks
```

## Перевірити зміни

```bash
uv run python check.py
```

Команда перевіряє стиль, типи й тести обох мов: ruff, mypy, pytest для Python і Biome, TypeScript, Vitest для сторінки. `--fix` сама виправляє стиль і оновлює файли, створені з Python. Хук перед комітом робить те саме без тестів.

Один прохід у справжньому вікні, зі знімком і кліками:

```bash
uv run python tests/window.py --smooth --photo window.png
```

На кожен пуш GitHub (`.github/workflows/ci.yml`) запускає перевірку в Linux і Windows, а у Windows ще й відкриває вікно. Його знімок лежить у результатах запуску, `window-windows`.

## Як усе влаштовано

Програма складається з двох частин. Python рахує політ і тримає вікно. Сторінка в цьому вікні, на TypeScript, показує сцену й панелі.

```text
omyn/              програма, Python
  core/            логіка: лише Python і numpy
  session/         команди людини й політ
  data/            файли, міста, налаштування
  contract/        повідомлення між програмою і сторінкою
  desktop/         вікно, потоки
  assets/page/     зібрана сторінка, у git її немає
ui/                сторінка, TypeScript
  link/            зв'язок із програмою
  state/           останній знімок, вибране, плавний рух
  scene/           сцена, three.js
  panels/          панелі, React
  theme/           кольори
  texts/           українська й англійська
```

Хто кого може знати, перевіряє `tests/test_borders.py`:

| Частина | Знає |
|---|---|
| `core` | нікого |
| `session`, `data` | `core` |
| `contract` | `core`, `session`, `data` |
| `desktop` | усіх |
| `ui/link`, `ui/theme`, `ui/texts` | нікого |
| `ui/state` | `ui/link` |
| `ui/scene`, `ui/panels` | `ui/state`, `ui/theme`, `ui/texts`, але не одна одну |

## Правила

- Коментарі й докстрінги українською, назви в коді англійською.
- Потік вікна нічого не рахує. Поки він зайнятий, сцена стоїть. Політ живе в потоці сесії (`omyn/desktop/session_thread.py`).
- Сценарій і знімок політу незмінні: дія створює новий сценарій, крок — новий знімок.
- Одиниці: метри (`x` на схід, `y` на північ), м/с, секунди, градуси від півночі за годинниковою стрілкою. Осі three.js знає лише `ui/scene/axes.ts`.
- Числа, від яких залежить політ, лише в `omyn/core/config.py`, з одиницею виміру.
- Слова для людини лише в `ui/texts`, обома мовами. Python віддає код і числа.
- Сторінка не ходить в інтернет: вікно цього не дозволяє.
- Версії бібліотек записано точно, у `pyproject.toml` і `ui/package.json`.

## Змінити повідомлення

Повідомлення описано один раз, у Python: команди в `omyn/session/commands.py`, новини в `omyn/session/updates.py`, решта в `omyn/contract/messages.py`. Після зміни створи файли для сторінки, це `ui/link/contract.ts` і `ui/link/samples.ts`:

```bash
uv run python -m omyn.contract
```

## Робити вигляд без програми

```bash
npm --prefix ui run dev
```

Сторінка відкриється у звичайному браузері й покаже записаний політ. Зміни в коді видно одразу.

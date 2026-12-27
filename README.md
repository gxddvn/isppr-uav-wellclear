# ISPPR-UAV-WellClear

[![CI](https://github.com/gxddvn/isppr-uav-wellclear/actions/workflows/ci.yml/badge.svg)](https://github.com/gxddvn/isppr-uav-wellclear/actions/workflows/ci.yml)

**Українська** · [English](#in-english)

**Omyn** (Омин) — коротка назва програми, від слова «оминути».

Симулятор, який допомагає оператору безпілотника уникати зіткнень: показує політ у 3D, рахує, з ким і коли він зблизиться, і радить маневр.

> **Програму перебудовуємо.** Уже є карта міста, редактор сцени, маршрути, загрози, поради, готові сценарії та пошук інших міст. Попереду остання перевірка й збірка, яку можна завантажити й відкрити без терміналу.
>
> Попередня версія працює, вона лежить за тегом [`v0.9.0`](https://github.com/gxddvn/isppr-uav-wellclear/tree/v0.9.0), там і її опис.

## Як запустити

Потрібні [uv](https://docs.astral.sh/uv/) і [Node.js](https://nodejs.org) 22.12 або новіший. Python 3.12 uv поставить сам. На диску програма займе близько 1,5 ГБ, найбільше важить вікно Qt.

```bash
git clone https://github.com/gxddvn/isppr-uav-wellclear.git
cd isppr-uav-wellclear
uv run omyn
```

Перший запуск довший: завантажуються бібліотеки й збирається сторінка. Далі програма відкривається за кілька секунд.

З іншої теки: `uv run --project <шлях до isppr-uav-wellclear> omyn`.

Відкриється сцена «Лоб у лоб»: натисни «Старт», і секунд за дванадцять з'являться загроза й порада. Інші готові сценарії лежать у меню зліва вгорі.

Вікно перевірено на macOS.

## Як програма вирішує

Формули, джерела чисел і чесні обмеження: [docs/logic.md](docs/logic.md).

## Для розробки

Як влаштовано код і як перевірити зміни: [CONTRIBUTING.md](CONTRIBUTING.md).

## Ліцензія

Автор: [gxddvn](https://github.com/gxddvn). Код під ліцензією Apache License 2.0, див. [LICENSE](LICENSE). Чужі бібліотеки мають свої ліцензії, їх перелічено в [NOTICE](NOTICE).

Карти: © учасники [OpenStreetMap](https://www.openstreetmap.org/copyright), ліцензія ODbL 1.0.

---

# In English

**Omyn** is the short name of the program. It comes from the Ukrainian word for "to go around".

A simulator that helps a drone operator avoid collisions. It shows a flight in 3D, works out whom the drone will come close to and when, and advises a maneuver.

> **The program is being rebuilt.** The city map, the scene editor, routes, threats, advice, ready-made scenarios and the search for other cities are ready. The final check and a build that opens without a terminal are still to come.
>
> The previous version works. It is kept under the tag [`v0.9.0`](https://github.com/gxddvn/isppr-uav-wellclear/tree/v0.9.0), together with its description.

## Run it

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org) 22.12 or newer. uv installs Python 3.12 by itself. The program takes about 1.5 GB of disk space, most of it for the Qt window.

```bash
git clone https://github.com/gxddvn/isppr-uav-wellclear.git
cd isppr-uav-wellclear
uv run omyn
```

The first start takes longer: libraries are downloaded and the page is built. After that the program opens in a few seconds.

From another folder: `uv run --project <path to isppr-uav-wellclear> omyn`.

The "Head-on" scene opens: press Start, and in about twelve seconds a threat and advice appear. The other ready-made scenarios are in the menu at the top left.

The window has been checked on macOS.

## How it decides

The formulas, the sources of the numbers and the honest limits: [docs/logic.en.md](docs/logic.en.md).

## License

Author: [gxddvn](https://github.com/gxddvn). The code is under the Apache License 2.0, see [LICENSE](LICENSE). Other people's libraries keep their own licenses, listed in [NOTICE](NOTICE).

Maps: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, under the ODbL 1.0.

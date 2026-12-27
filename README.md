# ISPPR-UAV-WellClear

[![CI](https://github.com/gxddvn/isppr-uav-wellclear/actions/workflows/ci.yml/badge.svg)](https://github.com/gxddvn/isppr-uav-wellclear/actions/workflows/ci.yml)

**Українська** · [English](#in-english)

**Omyn** (Омин) — коротка назва програми, від слова «оминути».

Симулятор, який допомагає оператору безпілотника уникати зіткнень: показує політ у 3D, рахує, з ким і коли він зблизиться, і радить маневр.

> **Програму перебудовуємо.** Уже є карта міста, апарати, загрози на сцені, поради та профіль висоти. Редактор сцени, збереження й вибір міста ще попереду, тож поки що відкривається одна готова сцена.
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

Натисни «Старт», а потім на будь-який апарат. Щоб побачити загрози й поради, відкрий готовий сценарій: `uv run python tests/demo.py dense`.

Вікно перевірено на macOS.

## Для розробки

Як влаштовано код і як перевірити зміни: [CONTRIBUTING.md](CONTRIBUTING.md).

## Ліцензія

Автор: [gxddvn](https://github.com/gxddvn). Код під ліцензією Apache License 2.0, див. [LICENSE](LICENSE). Чужі бібліотеки мають свої ліцензії, їх перелічено в [NOTICE](NOTICE).

Карти: © учасники [OpenStreetMap](https://www.openstreetmap.org/copyright), ліцензія ODbL 1.0.

---

# In English

**Omyn** is the short name of the program. It comes from the Ukrainian word for "to go around".

A simulator that helps a drone operator avoid collisions. It shows a flight in 3D, works out whom the drone will come close to and when, and advises a maneuver.

> **The program is being rebuilt.** The city map, the aircraft, threats on the scene, advice and the altitude profile are ready. The scene editor, saving and the choice of a city are still to come, so for now the program opens one ready scene.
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

Press Start, then click any aircraft. To see threats and advice, open a ready scenario: `uv run python tests/demo.py dense`.

The window has been checked on macOS.

## License

Author: [gxddvn](https://github.com/gxddvn). The code is under the Apache License 2.0, see [LICENSE](LICENSE). Other people's libraries keep their own licenses, listed in [NOTICE](NOTICE).

Maps: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, under the ODbL 1.0.

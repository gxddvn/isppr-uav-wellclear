# ISPPR-UAV-WellClear

[![CI](https://github.com/gxddvn/isppr-uav-wellclear/actions/workflows/ci.yml/badge.svg)](https://github.com/gxddvn/isppr-uav-wellclear/actions/workflows/ci.yml)

**Українська** · [English](#in-english)

**Omyn** (Омин) — коротка назва програми, від слова «оминути».

Симулятор, який допомагає оператору безпілотника уникати зіткнень: показує політ над Києвом у 3D, рахує, з ким і коли БПЛА зблизиться, і радить маневр.

![Вікно програми: літак наближається, програма радить повернути вправо](docs/window.png)

Це навчальний проєкт. Зони, пороги й висоти районів умовні, для справжніх польотів вони не годяться.

## Що вміє

- **Сцена.** Карта доріг Києва, 10 районів із мінімальними висотами, БПЛА, літаки, циліндри й сфери. Об'єкти можна додавати, рухати й видаляти.
- **Тривога.** Програма дивиться на 10 секунд уперед і показує рівень тривоги, від кого загроза і наскільки близько він буде.
- **Порада.** Чотири маневри: вліво, вправо, підйом, спуск. Для кожного — найменша відстань і ризик, а найкращий названо окремо. Після маневру БПЛА сам повертається на маршрут.
- **Хто вирішує.** Програма або лише радить, або маневрує сама, якщо оператор мовчить 3 секунди (у червоній зоні — 1). Тоді вона обирає за критерієм Гурвіца, а в червоній зоні — Вальда, зважаючи на те, що можуть зробити інші апарати.
- **Висоти.** БПЛА не опускається нижче мінімальної висоти району й запасу 5 м, а перед вищим районом піднімається заздалегідь.
- **Файли.** Сцену можна зберегти й відкрити, у теці `templates` є готові.

## Як запустити

Потрібен Python 3.12 і близько 1 ГБ на диску: найбільше займає PyTorch.

macOS і Linux:

```bash
git clone https://github.com/gxddvn/isppr-uav-wellclear.git
cd isppr-uav-wellclear
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app.main
```

Windows:

```bash
git clone https://github.com/gxddvn/isppr-uav-wellclear.git
cd isppr-uav-wellclear
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m app.main
```

Немає Python 3.12, але є [uv](https://docs.astral.sh/uv/)? Заміни третій рядок на `uv venv --python 3.12 --seed`, він завантажить потрібну версію.

Відкриється сцена, де літак летить назустріч БПЛА. Натисни «Старт» і за кілька секунд обери один із маневрів.

Вікно перевірено на macOS. На Linux і Windows автоматично перевіряються лише тести, без екрана. На Linux можуть знадобитися системні бібліотеки, їх перелічено в [ci.yml](.github/workflows/ci.yml).

## Керування

| Дія | Миша або тачпад |
|---|---|
| Повернути камеру | Тягнути порожнє місце сцени. Або правою кнопкою звідусіль |
| Наблизити чи віддалити | Коліщатко або два пальці |
| Вибрати об'єкт | Натиснути на нього |
| Перемістити об'єкт | Тягнути його. Коли немає польоту |
| Повернути об'єкт | Тягнути його з Shift |

Камера завжди дивиться на перший БПЛА.

## Нейромережа

Нейромережа вчиться оцінювати, чи закінчиться зустріч небезпечним зближенням. Її **вимкнено**, бо вона не краща за просте правило, і ризик рахує формула. Перевірка на 10 000 зустрічей, яких мережа не бачила:

| | Квадрат помилки (менше — краще) | ROC AUC (більше — краще) |
|---|---|---|
| Правило «зараз ближче 34 м» | 0,0606 | 0,764 |
| Правило «за прогнозом буде ближче 32 м» | **0,0397** | **0,960** |
| Нейромережа | 0,0451 | 0,946 |

```bash
.venv/bin/python -m ml.train_model   # навчити
.venv/bin/python -m ml.evaluation    # порівняти з правилами
```

Увімкнути її можна в `core/config.py`, `NETWORK_ENABLED`. Вона може лише підняти ризик, а не знизити.

## Оновити карту

Програмі це не потрібно, готова карта вже тут. Команда завантажує дороги й райони з OpenStreetMap і перезаписує файли в `app/assets/maps`:

```bash
.venv/bin/pip install -r requirements-map.txt
.venv/bin/python -m core.map_generator
```

## Для розробки

Як перевірити зміни й за якими правилами написано код: [CONTRIBUTING.md](CONTRIBUTING.md).

## Ліцензія

Автор: [gxddvn](https://github.com/gxddvn). Код під ліцензією Apache License 2.0, див. [LICENSE](LICENSE).

Ця ліцензія стосується лише коду. На 3D-моделі й карту вона не поширюється, у них свої ліцензії (див. [NOTICE](NOTICE)).

## Автори моделей і карти

- Літак: [«[MWT] F-22 Raptor»](https://sketchfab.com/3d-models/mwt-f-22-raptor-220f64e56c5a4474a61d3f6c9e6a4cfb), автор [xlisov](https://sketchfab.com/xlisov74), ліцензія [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (без комерційного використання)
- БПЛА: [«UAV»](https://sketchfab.com/3d-models/uav-e39be240a697462c945e96a9a0f5d9d3), автор [dread_comrade](https://sketchfab.com/dread_comrade), ліцензія [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Карта й межі районів: [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ліцензія [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)

---

# In English

**Omyn** is the short name of the program. It comes from the Ukrainian word for "to go around".

A simulator that helps a drone operator avoid collisions. It shows a flight over Kyiv in 3D, works out whom the UAV will come close to and when, and advises a maneuver. The interface is in Ukrainian.

This is a study project. The zones, thresholds and district heights are made up and are not fit for real flights.

## What it does

- **Scene.** A road map of Kyiv, 10 districts with minimum altitudes, UAVs, planes, cylinders and spheres. You can add, move and delete objects.
- **Alarm.** The program looks 10 seconds ahead and shows the alarm level, who the threat is and how close it will come.
- **Advice.** Four maneuvers: left, right, climb, descend. Each comes with the closest distance and the risk, and the best one is named. After the maneuver the UAV returns to its route.
- **Who decides.** The program either only advises or maneuvers by itself when the operator stays silent for 3 seconds (1 second in the red zone). It then chooses by the Hurwicz criterion, or by the Wald criterion in the red zone, taking into account what the others may do.
- **Altitude.** The UAV never descends below the minimum altitude of the district plus a 5 m margin, and climbs early before a higher district.
- **Files.** A scene can be saved and opened, the `templates` folder has ready ones.

## Run it

You need Python 3.12 and about 1 GB of disk space, most of it for PyTorch.

macOS and Linux:

```bash
git clone https://github.com/gxddvn/isppr-uav-wellclear.git
cd isppr-uav-wellclear
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app.main
```

Windows:

```bash
git clone https://github.com/gxddvn/isppr-uav-wellclear.git
cd isppr-uav-wellclear
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m app.main
```

No Python 3.12, but you have [uv](https://docs.astral.sh/uv/)? Replace the third line with `uv venv --python 3.12 --seed`, it downloads the right version.

A scene opens where a plane flies towards the UAV. Press «Старт» (Start) and pick one of the maneuvers a few seconds later.

The window has been checked on macOS. On Linux and Windows only the tests run automatically, without a screen. Linux may need system libraries, they are listed in [ci.yml](.github/workflows/ci.yml).

## Controls

| Action | Mouse or trackpad |
|---|---|
| Turn the camera | Drag an empty part of the scene. Or drag anywhere with the right button |
| Zoom | Wheel or two fingers |
| Select an object | Click it |
| Move an object | Drag it. Only when nothing is flying |
| Turn an object | Drag it with Shift |

The camera always looks at the first UAV.

## Neural network

The network learns to tell whether an encounter ends in a dangerous approach. It is **off** because it is no better than a simple rule, and the risk comes from a formula. Checked on 10,000 encounters the network has never seen:

| | Squared error (lower is better) | ROC AUC (higher is better) |
|---|---|---|
| Rule "closer than 34 m now" | 0.0606 | 0.764 |
| Rule "forecast to come closer than 32 m" | **0.0397** | **0.960** |
| Neural network | 0.0451 | 0.946 |

```bash
.venv/bin/python -m ml.train_model   # train
.venv/bin/python -m ml.evaluation    # compare with the rules
```

To turn it on, set `NETWORK_ENABLED` in `core/config.py`. It can only raise the risk, never lower it.

## Update the map

The program does not need this, a ready map is included. The command downloads roads and districts from OpenStreetMap and overwrites the files in `app/assets/maps`:

```bash
.venv/bin/pip install -r requirements-map.txt
.venv/bin/python -m core.map_generator
```

## Development

How to check your changes and the rules of the code: [CONTRIBUTING.md](CONTRIBUTING.md) (in Ukrainian).

## License

Author: [gxddvn](https://github.com/gxddvn). The code is licensed under the Apache License 2.0, see [LICENSE](LICENSE).

This license covers the source code only. The 3D models and the map have their own licenses, see [NOTICE](NOTICE).

## Credits

- Plane: ["[MWT] F-22 Raptor"](https://sketchfab.com/3d-models/mwt-f-22-raptor-220f64e56c5a4474a61d3f6c9e6a4cfb) by [xlisov](https://sketchfab.com/xlisov74), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (no commercial use)
- UAV: ["UAV"](https://sketchfab.com/3d-models/uav-e39be240a697462c945e96a9a0f5d9d3) by [dread_comrade](https://sketchfab.com/dread_comrade), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Map and district borders: [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)

# ISPPR-UAV-WellClear

[![CI](https://github.com/gxddvn/isppr-uav-wellclear/actions/workflows/ci.yml/badge.svg)](https://github.com/gxddvn/isppr-uav-wellclear/actions/workflows/ci.yml)

ISPPR-UAV-WellClear – програмний модуль для моделювання та реалізації інтелектуальної системи підтримки прийняття рішень (ІСППР) оператора безпілотних авіаційних комплексів (БАК) для уникнення зіткнень у завантаженому повітряному просторі.

# Purpose / Мета

- Підвищення безпеки BVLOS-польотів малих БАК

- Оптимізація траєкторій при потенційній загрозі зіткнення

- Мінімізація ризику Near Mid-Air Collision (NMAC)

- Підтримка моделювання корельованих та некорельованих зустрічей з іншими повітряними суднами

# Key Features / Ключові можливості

- Моделювання дій оператора БАК під час конфліктних ситуацій

- Інтеграція алгоритмів "Well Clear" для малих БАК (sUAS)

- Використання нейронних мереж та методів ШІ для прийняття рішень

- Симуляції та аналіз ризику для оптимального маршруту польоту

- Обробка великих аеронавігаційних даних

# Usage / Використання
# Клонувати репозиторій
git clone https://github.com/gxddvn/ISPPR-UAV-WellClear.git

# Встановити залежності (приклад для Python)
pip install -r requirements.txt

# Запуск симуляції або модуля прийняття рішень
python run_simulation.py

# Neural network / Нейромережа

Нейромережа вчиться оцінювати, чи закінчиться зустріч небезпечним зближенням. За замовчуванням її **вимкнено**, ризик рахує формула: на 10 000 зустрічей, яких мережа не бачила, вона помиляється більше за правило з одного рядка.

| | Квадрат помилки (менше — краще) | ROC AUC (більше — краще) |
|---|---|---|
| Правило «зараз ближче 34 м» | 0,0606 | 0,764 |
| Правило «за прогнозом буде ближче 32 м» | **0,0397** | **0,960** |
| Нейромережа | 0,0451 | 0,946 |

```bash
python -m ml.train_model   # навчити
python -m ml.evaluation    # порівняти з правилами
```

Увімкнути мережу можна в `core/config.py`, `NETWORK_ENABLED`. Вона може лише підняти ризик, а не знизити.

# License / Ліцензія

Apache License 2.0 – див. LICENSE

Ця ліцензія стосується лише коду. На 3D-моделі й карту вона не поширюється, у них свої ліцензії (див. [NOTICE](NOTICE)).

# Credits / Автори моделей і карти

- Літак: [«[MWT] F-22 Raptor»](https://sketchfab.com/3d-models/mwt-f-22-raptor-220f64e56c5a4474a61d3f6c9e6a4cfb), автор [xlisov](https://sketchfab.com/xlisov74), ліцензія [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (без комерційного використання)
- БПЛА: [«UAV»](https://sketchfab.com/3d-models/uav-e39be240a697462c945e96a9a0f5d9d3), автор [dread_comrade](https://sketchfab.com/dread_comrade), ліцензія [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Карта й межі районів: [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ліцензія [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)


# ISPPR-UAV-WellClear

ISPPR-UAV-WellClear is a software module for modeling and implementing an Intelligent Decision Support System (IDSS) for unmanned aircraft system (UAS) operators to avoid collisions in congested airspace.

# Purpose

- Enhance safety of BVLOS operations for small UAS

- Optimize trajectories under potential collision threats

- Minimize the risk of Near Mid-Air Collision (NMAC)

- Support modeling of both correlated and uncorrelated encounters with other aircraft

# Key Features

- Model UAS operator actions during potential conflict scenarios

- Integrate "Well Clear" algorithms for small UAS (sUAS)

- Utilize neural networks and AI methods for decision-making

- Simulations and risk analysis for optimal flight path selection

- Processing of large aeronautical datasets

# Usage
# Clone the repository
git clone https://github.com/gxddvn/ISPPR-UAV-WellClear.git

# Install dependencies (example for Python)
pip install -r requirements.txt

# Run the simulation or decision module
python run_simulation.py

# Neural network

The network learns to tell whether an encounter ends in a dangerous approach. It is **off by default** and the risk comes from a formula: on 10,000 encounters it has never seen, the network makes larger errors than a one-line rule.

| | Squared error (lower is better) | ROC AUC (higher is better) |
|---|---|---|
| Rule "closer than 34 m now" | 0.0606 | 0.764 |
| Rule "forecast to come closer than 32 m" | **0.0397** | **0.960** |
| Neural network | 0.0451 | 0.946 |

```bash
python -m ml.train_model   # train
python -m ml.evaluation    # compare with the rules
```

To turn it on, set `NETWORK_ENABLED` in `core/config.py`. The network can only raise the risk, never lower it.

# License

Apache License 2.0 – see LICENSE

This license covers the source code only. The 3D models and the map have their own licenses, see [NOTICE](NOTICE).

# Credits

- Plane: ["[MWT] F-22 Raptor"](https://sketchfab.com/3d-models/mwt-f-22-raptor-220f64e56c5a4474a61d3f6c9e6a4cfb) by [xlisov](https://sketchfab.com/xlisov74), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (no commercial use)
- UAV: ["UAV"](https://sketchfab.com/3d-models/uav-e39be240a697462c945e96a9a0f5d9d3) by [dread_comrade](https://sketchfab.com/dread_comrade), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Map and district borders: [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)

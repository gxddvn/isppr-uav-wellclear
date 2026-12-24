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

# License

Apache License 2.0 – see LICENSE

This license covers the source code only. The 3D models and the map have their own licenses, see [NOTICE](NOTICE).

# Credits

- Plane: ["[MWT] F-22 Raptor"](https://sketchfab.com/3d-models/mwt-f-22-raptor-220f64e56c5a4474a61d3f6c9e6a4cfb) by [xlisov](https://sketchfab.com/xlisov74), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (no commercial use)
- UAV: ["UAV"](https://sketchfab.com/3d-models/uav-e39be240a697462c945e96a9a0f5d9d3) by [dread_comrade](https://sketchfab.com/dread_comrade), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Map and district borders: [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)

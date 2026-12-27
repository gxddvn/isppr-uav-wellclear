"""
Усі числа, від яких залежить політ. Біля кожного — одиниця виміру й джерело.

«Наше припущення» — джерела немає, число підібрано так, щоб сценарії поводилися правдоподібно.
"""

from dataclasses import dataclass

STEP_S = 0.05  # крок політу, секунди. Завжди той самий, тому той самий сценарій дає той самий політ


# --- межі апаратів ---
@dataclass(frozen=True, slots=True)
class Limits:
    """На що здатен апарат. Швидкості в м/с."""

    slowest: float  # 0 — уміє зависати
    fastest: float
    usual: float  # з такою швидкістю апарат з'являється на сцені
    climb: float
    descent: float
    turn: float  # градусів за секунду
    push: float  # розгін і гальмування, м/с²


# Швидкості: DJI Mavic 3 Pro, https://www.dji.com/mavic-3-pro/specs — 21 м/с, підйом 8, спуск 6, нахил до 35°.
# Поворот — наше припущення: з таким нахилом на 15 м/с виходить 26° за секунду. Розгін теж наше припущення.
QUADCOPTER = Limits(slowest=0, fastest=21, usual=15, climb=8, descent=6, turn=25, push=4)

# Швидкості: DJI Avata 2, https://www.dji.com/avata-2/specs — 27 м/с, підйом і спуск 9.
# Поворот і розгін — наше припущення.
FPV = Limits(slowest=0, fastest=27, usual=20, climb=9, descent=9, turn=40, push=6)

# Швидкості: UAV Factory Penguin B, https://www.unmannedsystemstechnology.com/wp-content/uploads/2014/11/Penguin-B-Datasheet.pdf
# — до 36 м/с, звичайна 22, звалювання 13. Підйом, спуск і розгін — наше припущення.
# Поворот — наше припущення: крен 30° на швидкості 25 м/с дає 13° за секунду.
WING = Limits(slowest=14, fastest=36, usual=22, climb=4, descent=5, turn=13, push=2)

# Cessna 172S: крейсерська до 124 вузлів (64 м/с), підйом 730 футів за хвилину (3,7 м/с), звалювання 48 вузлів (25 м/с):
# https://cessna.txtav.com/en/piston/cessna-skyhawk. Поворот 3° за секунду — стандартний, FAA-H-8083-15B.
# Спуск і розгін — наше припущення.
PLANE = Limits(slowest=27, fastest=64, usual=50, climb=3.7, descent=5, turn=3, push=1)

# Robinson R44: крейсерська до 109 вузлів (56 м/с), підйом понад 1000 футів за хвилину (5 м/с):
# https://www.robinsonheli.com/helicopters/r44-raven-ii-clipper-ii. Поворот стандартний, як у літака.
# Спуск і розгін — наше припущення.
HELICOPTER = Limits(slowest=0, fastest=56, usual=45, climb=5, descent=5, turn=3, push=2)


# --- межі сцени: більшого не ввести й не відкрити з файлу ---
FARTHEST = 200_000.0  # від центру міста, метри
HIGHEST = 10_000.0  # висота апаратів і перешкод, метри
HIGHEST_DISTRICT = 5000.0  # мінімальна висота району, метри
WIDEST = 20_000.0  # радіус перешкоди, метри
MOST_AIRCRAFT = 100
MOST_OBSTACLES = 500
MOST_POINTS = 500  # точок в одному маршруті
SLOWEST_ON_ROUTE = 0.5  # повільніше маршрутом не летять: інакше до точки ніколи не долетіти, м/с

# --- мінімальна висота ---
MIN_ALTITUDE = 30.0  # де районів немає або їм нічого не задано, метри. Наше припущення
MIN_ALTITUDE_MARGIN = 5.0  # на стільки вище за дозволене тримається дрон, метри. Наше припущення, ще з першої версії

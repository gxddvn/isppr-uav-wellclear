"""Карта: місця, відстані й час польоту збігаються зі справжнім Києвом."""

import math

import numpy as np
import pytest
from PyQt6.QtGui import QImage

from core import config
from core.paths import MAPS_DIR
from tests.world import World, kyiv_map, uav

MAIDAN = (30.5234, 50.4501)  # довгота, широта
VDNH = (30.4776, 50.3817)
TROIESHCHYNA = (30.6020, 50.5120)
KOTSIUBYNSKE = (30.3317, 50.4908)


def earth_distance(a, b):
    """Відстань по кулі, метри. Рахується незалежно від програми."""
    (lon1, lat1), (lon2, lat2) = (map(math.radians, point) for point in (a, b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


@pytest.mark.parametrize("a, b", [(MAIDAN, VDNH), (MAIDAN, TROIESHCHYNA), (VDNH, TROIESHCHYNA)])
def test_distance_on_the_map_is_the_real_one(a, b):
    city = kyiv_map()
    assert math.dist(city.to_scene(*a), city.to_scene(*b)) == pytest.approx(earth_distance(a, b), rel=0.005)


@pytest.mark.parametrize(
    "place, district",
    [
        ((30.5170, 50.4540), "Шевченківський район"),  # Золоті ворота
        ((30.5573, 50.4346), "Печерський район"),  # Лавра
        ((30.5157, 50.4640), "Подільський район"),  # Контрактова площа
        ((30.4776, 50.3817), "Голосіївський район"),  # ВДНГ
        ((30.4482, 50.4017), "Солом’янський район"),  # аеропорт «Київ»
        ((30.3553, 50.4577), "Святошинський район"),  # метро «Академмістечко»
        ((30.4983, 50.5012), "Оболонський район"),  # метро «Оболонь»
        ((30.6020, 50.5120), "Деснянський район"),  # Троєщина
        ((30.5980, 50.4559), "Дніпровський район"),  # метро «Лівобережна»
        ((30.6845, 50.4093), "Дарницький район"),  # метро «Бориспільська»
    ],
)
def test_known_places_are_in_their_districts(place, district):
    city = kyiv_map()
    assert city.find_district(*city.to_scene(*place)).name == district


def test_town_inside_a_district_does_not_belong_to_it():
    """Коцюбинське з усіх боків оточене Святошинським районом, але це вже область."""
    city = kyiv_map(min_altitude=40)
    x, z = city.to_scene(*KOTSIUBYNSKE)
    assert city.find_district(x, z) is None
    assert city.min_altitude_at(x, z) == 0
    for dx, dz in [(3000, 0), (-3000, 0), (0, 3000), (0, -3000)]:
        assert city.find_district(x + dx, z + dz).name == "Святошинський район"


def test_uav_climbs_when_it_leaves_that_town():
    x, z = kyiv_map().to_scene(*KOTSIUBYNSKE)
    world = World([uav(x=x, y=20, z=z, course=180, speed=120)], min_altitude=40)
    world.start()
    for _ in range(int(60 / config.STEP_S)):
        world.step()
        assert world.uav.altitude >= world.flight.kyiv_map.min_altitude_at(world.uav.position[0], world.uav.position[2])
    assert world.uav.altitude >= 40


def test_roads_on_the_picture_match_the_district_borders():
    """
    Межі районів часто йдуть уздовж доріг. Якщо картинку розтягнуто на правильну територію,
    на дороги лягає помітно більше меж, ніж коли її розтягнуто хоч на 1 % інакше.
    """
    city = kyiv_map()
    picture = QImage(str(MAPS_DIR / "kyiv_map.png")).convertToFormat(QImage.Format.Format_Grayscale8)
    height, width = picture.height(), picture.width()
    pixels = np.frombuffer(picture.constBits().asstring(picture.sizeInBytes()), dtype=np.uint8)
    roads = pixels.reshape(height, picture.bytesPerLine())[:, :width] < 128
    borders = np.concatenate([corners for district in city.districts for corners in district.corners])

    def on_roads(stretch):
        x, z = (borders / (np.array(city.half_size) * stretch)).T  # від -1 до 1
        column, row = ((1 - x) / 2 * width).astype(int), ((1 - z) / 2 * height).astype(int)
        inside = (column >= 0) & (column < width) & (row >= 0) & (row < height)
        return roads[row[inside], column[inside]].mean()

    assert on_roads(1) > 1.3 * max(on_roads(0.99), on_roads(1.01))


def test_east_is_on_the_right_when_north_is_ahead():
    """Камера дивиться на північ, уздовж +z, тому праворуч від неї — від'ємний x."""
    city = kyiv_map()
    (maidan_x, maidan_z), (troieshchyna_x, troieshchyna_z) = city.to_scene(*MAIDAN), city.to_scene(*TROIESHCHYNA)
    assert troieshchyna_x < maidan_x
    assert troieshchyna_z > maidan_z


def test_flight_between_two_places_takes_as_long_as_the_speed_says():
    start, finish = (kyiv_map().to_scene(*place) for place in (MAIDAN, VDNH))
    course = math.degrees(math.atan2(finish[0] - start[0], finish[1] - start[1]))
    world = World([uav(x=start[0], z=start[1], course=course, speed=120)])
    world.start()
    seconds = earth_distance(MAIDAN, VDNH) / (120 / 3.6)
    for _ in range(round(seconds / 0.05)):
        world.step()
    assert math.dist(finish, (world.uav.position[0], world.uav.position[2])) < 60  # з 8 кілометрів

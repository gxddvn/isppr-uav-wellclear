"""Карта: місця, відстані й час польоту збігаються зі справжнім Києвом."""

import math

import pytest

from tests.world import World, kyiv_map, uav

MAIDAN = (30.5234, 50.4501)  # довгота, широта
VDNH = (30.4776, 50.3817)
TROIESHCHYNA = (30.6020, 50.5120)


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

import dataclasses
import math
import random

import numpy as np
import pytest

from omyn.core import config, motion
from omyn.core.advisor import Criterion, Futures, Rule, advise, candidates, rule_for
from omyn.core.advisor.criteria import hurwicz, judge, laplace, savage, wald
from omyn.core.encounter import Meeting, encounters
from omyn.core.motion import Action, Maneuver, State
from omyn.core.world import (
    NO_DISTRICTS,
    Aircraft,
    Control,
    Ground,
    Kind,
    Obstacle,
    ObstacleKind,
    Place,
    Scenario,
    Waypoint,
)
from omyn.data.demos import CROSSING, DEMOS, DENSE, HEAD_ON, OVERTAKING, TOWER
from omyn.session import Events, Refusal, Refused, Session, Suggestions, Threats
from omyn.session import commands as do

STEPS = round(1 / config.STEP_S)


# --- критерії ---
TABLE = np.array([[0.9, 0.1, 0.8], [0.5, 0.4, 0.5], [0.6, 0.3, 0.9]])


def test_criteria_by_hand():
    assert wald(TABLE).tolist() == [0.1, 0.4, 0.3]
    assert savage(TABLE) == pytest.approx([1 - 0.3, 1 - 0.4, 1 - 0.3])
    assert hurwicz(TABLE, 0.75) == pytest.approx([0.3, 0.425, 0.45])
    assert laplace(TABLE) == pytest.approx([0.6, 1.4 / 3, 0.6])


@pytest.mark.parametrize(
    ("risk", "safe", "criterion"),
    [
        (0.2, 0.4, Criterion.LAPLACE),
        (0.5, 0.4, Criterion.HURWICZ),
        (0.8, 0.4, Criterion.WALD),
        (0.8, 0.5, Criterion.SAVAGE),  # від найгіршого випадку не рятує жоден маневр
    ],
)
def test_more_risk_means_more_caution(risk, safe, criterion):
    assert judge(TABLE, risk, safe)[0] is criterion


# --- які маневри можливі ---
def possible(kind, altitude=60.0, speed=None, floor=35.0):
    aircraft = Aircraft("a", kind, 1, Place(0, 0, altitude, 0), 0)
    speed = aircraft.limits.usual if speed is None else speed
    return aircraft, candidates(aircraft, State(0, 0, altitude, 0, speed), floor)


def test_altitude_stays_between_the_district_and_the_ceiling():
    _, found = possible(Kind.QUADCOPTER, altitude=60, floor=35)
    down = [one.amount for one in found if one.action is Action.DESCEND]
    up = [one.amount for one in found if one.action is Action.CLIMB]
    assert (max(down), max(up)) == (25, 60)
    _, found = possible(Kind.QUADCOPTER, altitude=35.4, floor=35)
    assert Action.DESCEND not in {one.action for one in found}
    _, found = possible(Kind.QUADCOPTER, altitude=150, floor=35)
    assert Action.CLIMB not in {one.action for one in found}  # вже вище за дозволене


def test_turns_are_the_same_on_both_sides():
    _, found = possible(Kind.WING)
    right = [one.amount for one in found if one.action is Action.RIGHT]
    assert right == [one.amount for one in found if one.action is Action.LEFT] == list(config.TURNS)


def test_speeds_are_within_limits_and_only_some_can_hover():
    for kind in (Kind.QUADCOPTER, Kind.FPV, Kind.WING):
        aircraft, found = possible(kind)
        assert (Maneuver(Action.HOVER) in found) == aircraft.can_hover
        speeds = [one.amount for one in found if one.action in (Action.SLOWER, Action.FASTER)]
        assert speeds and all(aircraft.limits.slowest <= speed <= aircraft.limits.fastest for speed in speeds)


def test_hanging_drone_can_only_change_altitude():
    _, found = possible(Kind.QUADCOPTER, speed=0)
    assert {one.action for one in found} == {Action.KEEP, Action.CLIMB, Action.DESCEND}


# --- порада на готових сценаріях ---
def until_advised(scenario):
    session = Session(scenario)
    session.execute(do.Start())
    for _ in range(120 * STEPS):
        for update in session.advance():
            if isinstance(update, Suggestions) and update.suggestions:
                return session, update.suggestions
    raise AssertionError("поради не було")


def last(session, kind):
    return next(update for update in session.everything() if isinstance(update, kind))


def follow(session, suggestion, number=0):
    maneuver = suggestion.options[number].maneuver
    return session.execute(do.Follow(suggestion.id, maneuver.action, maneuver.amount, maneuver.speed))


def fly(session, seconds):
    updates = []
    for _ in range(round(seconds * STEPS)):
        updates += session.advance()
    return updates


def events(session, code):
    return [event for event in last(session, Events).events if event.code == code]


def obedient(scenario, seconds=240):
    """Оператор одразу погоджується з кожною порадою."""
    session = Session(scenario)
    session.execute(do.Start())
    for _ in range(seconds * STEPS):
        for update in session.advance():
            if isinstance(update, Suggestions) and update.suggestions:
                follow(session, update.suggestions[0])
    return session


@pytest.mark.parametrize("control", Control)
@pytest.mark.parametrize("name", DEMOS)
def test_maneuver_removes_the_violation(name, control):
    """Слухає оператор чи діє сама програма — Well Clear не порушено, нових загроз немає, усі знову на маршруті."""
    scenario = dataclasses.replace(DEMOS[name], control=control)
    if control is Control.ADVISE:
        session = obedient(scenario)
    else:
        session = Session(scenario)
        session.execute(do.Start())
        fly(session, 200)
    levels = [event.level for event in events(session, "threat")]
    assert set(levels) == {"warning"}
    maneuvers = events(session, "maneuver")
    assert maneuvers and {event.by for event in maneuvers} == {"operator" if control is Control.ADVISE else "program"}
    assert [event.one for event in events(session, "return")] and len(events(session, "return")) == len(maneuvers)
    before = {one.id: one for one in scenario.aircraft}
    for now in session.frame().aircraft:
        start = before[now.id].start
        assert now.altitude == pytest.approx(start.altitude, abs=0.1)
        course = math.radians(start.course)
        aside = (now.x - start.x) * math.cos(course) - (now.y - start.y) * math.sin(course)
        assert aside == pytest.approx(0, abs=1)
        assert (now.course - start.course + 180) % 360 == pytest.approx(180, abs=1)


@pytest.mark.parametrize("name", DEMOS)
def test_criterion_and_scores_are_in_the_result(name):
    _, suggestions = until_advised(DEMOS[name])
    for suggestion in suggestions:
        assert suggestion.criterion in Criterion
        actions = [option.maneuver.action for option in suggestion.options]
        assert len(actions) == len(set(actions)) >= 4
        best, *others = suggestion.options
        assert best.safe and best.other and best.closest
        lawful = [option for option in others if not suggestion.rule or suggestion.rule.allows(option.maneuver.action)]
        assert all(best.score >= option.score - config.CLEARLY_BETTER for option in lawful if option.safe)
        [keep] = [option for option in suggestion.options if option.maneuver.action is Action.KEEP]
        assert not keep.safe
        assert len({option.score for option in suggestion.options}) > 1  # помилка UW-FIX-005: усі були однакові


def test_distances_in_the_advice_are_what_really_happens():
    session, [suggestion] = until_advised(HEAD_ON)
    follow(session, suggestion)
    wing, plane = [], []
    for _ in range(75 * STEPS):
        session.advance()
        a, b = session.frame().aircraft
        wing.append((a.x, a.y, a.altitude))
        plane.append((b.x, b.y, b.altitude))
    apart = np.array(plane) - np.array(wing)
    size = config.WELL_CLEAR_MANNED
    zones = np.hypot(np.hypot(apart[:, 0], apart[:, 1]) / size.radius, apart[:, 2] / size.height)
    closest = apart[zones.argmin()]
    promised = suggestion.options[0].closest
    assert np.hypot(*closest[:2]) == pytest.approx(promised.horizontal, abs=2)
    assert closest[2] == pytest.approx(promised.vertical, abs=1)


@pytest.mark.parametrize("name", DEMOS)
def test_drone_flies_the_path_it_was_shown(name):
    session, suggestions = until_advised(DEMOS[name])
    shown = suggestions[0]
    follow(session, shown)
    assert shown.since == session.frame().time
    for x, y, altitude in shown.path[:30]:
        now = next(one for one in session.frame().aircraft if one.id == shown.id)
        assert (now.x, now.y, now.altitude) == pytest.approx((x, y, altitude), abs=0.1)
        fly(session, 1)


def test_known_ways_out_of_demo_scenarios():
    """Що розводить за таблицею UW-DOC-005."""

    def safe(scenario, id):
        _, suggestions = until_advised(scenario)
        [found] = [one for one in suggestions if one.id == id]
        return {option.maneuver.action for option in found.options if option.safe}

    assert {Action.DESCEND, Action.LEFT, Action.RIGHT} <= safe(HEAD_ON, "wing")
    assert {Action.DESCEND, Action.CLIMB, Action.LEFT, Action.RIGHT} <= safe(OVERTAKING, "wing")
    assert {Action.HOVER, Action.DESCEND, Action.LEFT, Action.RIGHT} <= safe(CROSSING, "quad")
    assert {Action.LEFT, Action.CLIMB} <= safe(TOWER, "quad")


# --- правила польотів ---
@pytest.mark.parametrize(
    ("meeting", "course", "speed", "manned", "rule"),
    [
        (Meeting.HEAD_ON, 175, 20, False, Rule.HEAD_ON),
        (Meeting.OVERTAKING, 10, 8, True, Rule.OVERTAKE),
        (Meeting.OVERTAKING, 10, 25, True, None),  # обганяють його
        (Meeting.CROSSING, 270, 20, False, Rule.GIVE_WAY_RIGHT),
        (Meeting.CROSSING, 270, 20, True, Rule.GIVE_WAY_RIGHT),
        (Meeting.CROSSING, 90, 20, False, None),  # інший дрон ліворуч, поступається він
        (Meeting.CROSSING, 90, 20, True, Rule.GIVE_WAY_LEFT),
        (Meeting.CROSSING, 270, 0, True, None),
        (Meeting.ZONE, 270, 20, False, None),
    ],
)
def test_who_gives_way(meeting, course, speed, manned, rule):
    assert rule_for(meeting, State(0, 0, 60, 0, 15), State(0, 0, 60, course, speed), manned) is rule


def test_advice_follows_the_rules_of_the_air():
    """Поворот ліворуч теж безпечний, а в «лоб у лоб» навіть меншої ціни, але за правилами — праворуч."""
    for scenario, id, rule in (
        (HEAD_ON, "wing", Rule.HEAD_ON),
        (OVERTAKING, "wing", Rule.OVERTAKE),
        (CROSSING, "quad", Rule.GIVE_WAY_RIGHT),
    ):
        _, [suggestion, *_] = until_advised(scenario)
        assert (suggestion.id, suggestion.rule) == (id, rule)
        assert suggestion.options[0].maneuver.action is Action.RIGHT
        assert any(one.safe for one in suggestion.options if one.maneuver.action is Action.LEFT)


def test_head_on_turns_right_even_when_it_is_close():
    """Знімок flight-danger: на 50-й секунді програма радила ліворуч."""
    session, _ = until_advised(HEAD_ON)
    fly(session, 38)
    [suggestion] = last(session, Suggestions).suggestions
    assert suggestion.options[0].maneuver.action is Action.RIGHT


def test_safety_is_more_important_than_the_rules():
    """Праворуч стоїть заборонена зона: з літаком дрон розминеться ліворуч, і правило тут ні до чого."""
    zone = Obstacle("zone", ObstacleKind.ZONE, 1, 900, 600, top=500, radius=800)
    _, [suggestion, *_] = until_advised(dataclasses.replace(HEAD_ON, obstacles=(zone,)))
    best = suggestion.options[0]
    assert best.safe and best.maneuver.action is not Action.RIGHT
    assert suggestion.rule is None


def test_drone_that_gives_way_is_the_one_to_maneuver():
    """Обидва дрони бачать загрозу водночас. Відвертає той, у кого інший праворуч, хоч у списку він і другий."""
    first = Aircraft("first", Kind.QUADCOPTER, 1, Place(1000, 1000, 60, 270), 14)
    second = Aircraft("second", Kind.QUADCOPTER, 2, Place(0, 0, 60, 0), 14)
    session = Session(Scenario((first, second), control=Control.ACT))
    session.execute(do.Start())
    fly(session, 120)
    assert [event.one for event in events(session, "maneuver")] == ["second"]


# --- коли звичайних маневрів мало ---
def test_slow_drone_speeds_up_out_of_the_way():
    """Літак і повільний квадрокоптер: на півтора швидше замало, а на повній швидкості він встигає (сцена 242)."""
    way = Waypoint(-644, 153, 81), Waypoint(-2142, 224, 81)
    plane = Aircraft("plane", Kind.PLANE, 1, Place(2460.5, -1830.4, 80.6, 302.6), 38.9, way)
    quad = Aircraft("quad", Kind.QUADCOPTER, 1, Place(-632.2, -161, 80.2, 73.2), 9.4)
    session, [suggestion] = until_advised(Scenario((quad, plane), control=Control.ACT))
    assert Maneuver(Action.FASTER, 21) in [one.maneuver for one in suggestion.options if one.safe]
    fly(session, 100)
    assert {event.level for event in events(session, "threat")} == {"warning"}


def test_turn_and_speed_together_when_nothing_else_helps():
    """Два літаки, і дрон на 9 м/с посередині: ні поворот, ні швидкість окремо не рятують (сцена 256)."""
    fpv = Aircraft("fpv", Kind.FPV, 1, Place(-475.7, 477.7, 80.8, 135), 8.8)
    way = Waypoint(-3311, 156, 96), Waypoint(-4811, 140, 96)
    planes = (
        Aircraft("a", Kind.PLANE, 1, Place(4841.2, -1141.9, 96.1, 279), 58.2, way),
        Aircraft("b", Kind.PLANE, 2, Place(-4393.4, 3051.2, 80.1, 125), 61.4),
    )
    session, [suggestion] = until_advised(Scenario((fpv, *planes)))
    best = suggestion.options[0]
    assert best.safe and best.maneuver.speed == config.FPV.fastest
    follow(session, suggestion)
    fly(session, 100)
    assert {event.level for event in events(session, "threat")} == {"warning"}


def test_program_waits_for_the_operator_even_when_only_a_steep_turn_helps():
    """Рятує лише поворот на 150°. Він діятиме й за пів секунди, тож відбирати рішення в людини зарано."""
    quad = Aircraft("quad", Kind.QUADCOPTER, 1, Place(261, -102, 60, 335), 21)
    helicopters = (
        Aircraft("a", Kind.HELICOPTER, 1, Place(-1428, -718, 116, 258), 31),
        Aircraft("b", Kind.HELICOPTER, 2, Place(-1158, -988, 92, 54), 51),
    )
    session, [suggestion] = until_advised(Scenario((quad, *helicopters), control=Control.ACT))
    assert [one.maneuver for one in suggestion.options if one.safe] == [Maneuver(Action.RIGHT, 150)]
    assert suggestion.act_at > session.frame().time


# --- перешкоди ---
def around_tower(*maneuvers):
    ground = Ground(TOWER, NO_DISTRICTS)
    flight = motion.begin(TOWER, ground)
    for _ in range(25 * STEPS):
        flight = motion.advance(flight, ground)
    return Futures(flight, TOWER.obstacles, ground).try_out("quad", maneuvers)


def test_zone_is_not_a_way_out():
    left, right = Maneuver(Action.LEFT, 15), Maneuver(Action.RIGHT, 15)
    outcome = around_tower(left, right)
    assert outcome.violated[:, 0].tolist() == [False, True]
    assert outcome.nearest[1][0] == "zone"


def test_waiting_does_not_move_a_tower():
    _, [suggestion] = until_advised(TOWER)
    assert not {Action.HOVER, Action.SLOWER} & {option.maneuver.action for option in suggestion.options}


def test_mirrored_scene_gives_mirrored_scores():
    """Помилка UW-FIX-009: повороти були несиметричні."""

    def scene(side):
        wing = Aircraft("w", Kind.WING, 1, Place(0, 0, 100, 0), 25)
        plane = Aircraft("p", Kind.PLANE, 1, Place(side * 1500, 3000, 110, -side * 135), 50)
        return Scenario((wing, plane))

    def outcomes(side, *actions):
        ground = Ground(scene(side), NO_DISTRICTS)
        futures = Futures(motion.begin(scene(side), ground), (), ground)
        return futures.try_out("w", [Maneuver(action, angle) for action in actions for angle in config.TURNS])

    one, other = outcomes(1, Action.LEFT, Action.RIGHT), outcomes(-1, Action.RIGHT, Action.LEFT)
    assert one.zones == pytest.approx(other.zones, abs=1e-6)
    assert one.payoff[:, 0] == pytest.approx(other.payoff[:, 0], abs=1e-6)


# --- двоє дронів ---
def two_drones(altitude=60.0, bearing=180.0):
    away = math.radians(bearing + 180)
    return Scenario(
        (
            Aircraft("a", Kind.QUADCOPTER, 1, Place(0, 0, altitude, 0), 14),
            Aircraft(
                "b",
                Kind.QUADCOPTER,
                2,
                Place(-math.sin(away) * 0, 1400, altitude, 180) if bearing == 180 else Place(1000, 1000, altitude, 270),
                14,
            ),
        )
    )


def closest_zones(session, seconds):
    size, found = config.WELL_CLEAR_DRONES, math.inf
    for _ in range(seconds * STEPS):
        session.advance()
        a, b = session.frame().aircraft
        found = min(
            found, math.hypot(math.hypot(a.x - b.x, a.y - b.y) / size.radius, (a.altitude - b.altitude) / size.height)
        )
    return found


@pytest.mark.parametrize("bearing", [180, 270])
@pytest.mark.parametrize("altitude", [40, 60, 100])
def test_two_drones_part_when_both_listen_and_when_one_does(altitude, bearing):
    scenario = two_drones(altitude, bearing)
    for listeners in ("ab", "a", "b"):
        session, suggestions = until_advised(scenario)
        session.execute(do.Pause())
        assert {one.id for one in suggestions} == {"a", "b"}
        for suggestion in suggestions:
            if suggestion.id in listeners:
                assert suggestion.options[0].safe
                try:
                    follow(session, suggestion)
                except Refused as refused:  # перший уже розвів обох
                    assert refused.reason is Refusal.NO_ADVICE
        session.execute(do.Start())
        assert closest_zones(session, 100) >= 1


def test_advised_path_counts_even_far_from_the_usual_one():
    """Між ними 1800 м, і прямі шляхи не зійдуться ніколи. Але один послухає поради й полетить назустріч."""
    a = Aircraft("a", Kind.QUADCOPTER, 1, Place(0, 0, 60, 0), 15)
    b = Aircraft("b", Kind.QUADCOPTER, 2, Place(1800, 0, 60, 0), 15)
    scenario = Scenario((a, b))
    ground = Ground(scenario, NO_DISTRICTS)
    futures = Futures(motion.begin(scenario, ground), (), ground)
    futures.follow("b", Maneuver(Action.LEFT, 90))
    [towards] = futures.try_out("a", [Maneuver(Action.RIGHT, 90)]).violated
    assert (towards[0], towards[-1]) == (False, True)


def test_waiting_does_not_move_a_hanging_drone():
    """Дрон висить на шляху. Зависнути перед ним означало б чекати вічно."""
    me = Aircraft("me", Kind.QUADCOPTER, 1, Place(0, 0, 60, 0), 14)
    session, suggestions = until_advised(Scenario((me, Aircraft("h", Kind.QUADCOPTER, 2, Place(0, 900, 60, 0), 0))))
    offered = {option.maneuver.action for one in suggestions if one.id == "me" for option in one.options}
    assert Action.LEFT in offered
    assert not offered & {Action.HOVER, Action.SLOWER}


def test_hanging_drone_is_not_expected_to_fly_away():
    me = Aircraft("me", Kind.QUADCOPTER, 1, Place(0, 0, 60, 0), 14)
    scenario = Scenario((me, Aircraft("h", Kind.QUADCOPTER, 2, Place(80, 1000, 60, 174), 0)))
    ground = Ground(scenario, NO_DISTRICTS)
    outcome = Futures(motion.begin(scenario, ground), (), ground).try_out("me", [Maneuver(Action.KEEP)])
    assert not outcome.violated.any()  # інакше «трохи поверне» вивело б його просто назустріч


def test_second_drone_knows_what_the_first_was_told():
    """Обом «вище на 20» — і вони знову на одній висоті."""
    scenario = two_drones()
    ground = Ground(scenario, NO_DISTRICTS)
    futures = Futures(motion.begin(scenario, ground), (), ground)
    climb, descend = Maneuver(Action.CLIMB, 20), Maneuver(Action.DESCEND, 20)
    futures.follow("a", climb)
    outcome = futures.try_out("b", [climb, descend])
    assert outcome.violated[:, 0].tolist() == [False, False]  # якщо перший не послухає
    assert outcome.violated[:, -1].tolist() == [True, False]  # а якщо послухає, то вгору не можна
    assert futures.try_out("b", [climb]).payoff[0, -1] < config.SAFE_PAYOFF
    advice = advise(futures, "b", 0.5, waiting_helps=True)
    assert advice.best != climb


# --- випадкові сцени ---
def random_scene(seed):
    dice = random.Random(seed)
    aircraft = [Aircraft("me", Kind.QUADCOPTER, 1, Place(0, 0, 70, 0), 14)]
    for number in range(3):
        kind = dice.choice(list(Kind))
        limits = Aircraft("x", kind, 1, Place(0, 0, 0, 0), 0).limits
        # має бути поруч із «me» через 45 секунд
        course, speed = dice.uniform(0, 360), limits.usual
        x = dice.uniform(-60, 60) - math.sin(math.radians(course)) * speed * 45
        y = 14 * 45 + dice.uniform(-60, 60) - math.cos(math.radians(course)) * speed * 45
        aircraft.append(Aircraft(f"o{number}", kind, 2, Place(x, y, dice.uniform(55, 95), course), speed))
    towers = (Obstacle("t", ObstacleKind.TOWER, 1, dice.uniform(-300, 300), 14 * 45 + 100, 100, 5),)
    return Scenario(tuple(aircraft), towers)


@pytest.mark.parametrize("seed", range(12))
def test_safe_option_is_really_safe(seed):
    """Кожен безпечний варіант виконуємо справді: інші летять як зараз, і зустрічі з порушенням немає."""
    scenario = random_scene(seed)
    ground = Ground(scenario, NO_DISTRICTS)
    flight = motion.begin(scenario, ground)
    futures = Futures(flight, scenario.obstacles, ground)
    advice = advise(futures, "me", 0.5, waiting_helps=True)
    violations = {}
    for option in advice.options:
        order = motion.Order.begin(option.maneuver, flight.states()[0])
        other = motion.replan(flight.flying[0], 0, ground, None if option.maneuver.action is Action.KEEP else order)
        met = [one for one in encounters(flight.with_other(other), scenario.obstacles) if "me" in (one.one, one.other)]
        violations[option.maneuver] = any(one.violation_in is not None for one in met)
        nearest = min(met, key=lambda one: one.zones, default=None)
        if nearest and nearest.zones < 2:
            apart = nearest.closest
            assert option.closest.horizontal == pytest.approx(apart.horizontal, abs=0.01)
            assert abs(option.closest.vertical) == pytest.approx(abs(apart.vertical), abs=0.01)
    assert violations == {option.maneuver: not option.safe for option in advice.options}
    if any(option.safe for option in advice.options):
        assert advice.options[0].safe


# --- розмова з оператором ---
def test_program_only_advises_by_default():
    session = Session(HEAD_ON)
    session.execute(do.Start())
    fly(session, 80)
    assert not events(session, "maneuver")
    assert events(session, "threat")[-1].level == "critical"


def test_program_waits_for_an_answer():
    session, [suggestion] = until_advised(dataclasses.replace(HEAD_ON, control=Control.ACT))
    assert suggestion.act_at == 12 + config.SILENCE_WARNING_S
    fly(session, config.SILENCE_WARNING_S - 0.5)
    [waiting] = last(session, Suggestions).suggestions
    assert waiting.act_at == suggestion.act_at
    assert not events(session, "maneuver")
    fly(session, 0.5)
    [done] = events(session, "maneuver")
    assert (done.time, done.one, done.by) == (suggestion.act_at, "wing", "program")
    assert last(session, Suggestions).suggestions == ()


def test_program_has_time_for_everyone():
    """Двадцять пар летять лоб у лоб, і до порушення лише 13 секунд. Чужі маневри нікого не затримують."""
    pairs = [
        Aircraft(f"{name}{n}", Kind.QUADCOPTER, n + 1, Place(n % 10 * 2000, n // 10 * 3000 + y, 70, course), 14)
        for n in range(20)
        for name, y, course in (("a", 0, 0), ("b", 400, 180))
    ]
    session = Session(Scenario(tuple(pairs), control=Control.ACT))
    session.execute(do.Start())
    fly(session, 30)
    assert len(events(session, "maneuver")) == 20  # відвернув один із пари, другому вже нічого не загрожує
    assert {event.level for event in events(session, "threat")} <= {"warning", "danger"}


def test_program_does_not_wait_until_it_is_too_late():
    """Єдиний безпечний маневр — ліворуч на 90°, і за дев'ять секунд його вже не буде. Чекати десять не можна."""
    quad = Aircraft("quad", Kind.QUADCOPTER, 1, Place(823.7, -198.3, 104.76, 285.94), 11.5139)
    way = (Waypoint(-640.9, -460.5, 100.76), Waypoint(-1381.4, 843.9, 100.76))
    helicopter = Aircraft("heli", Kind.HELICOPTER, 2, Place(2197.9, 689.6, 100.76, 247.95), 36.6726, way)
    session, [suggestion] = until_advised(Scenario((quad, helicopter), control=Control.ACT))
    promised = suggestion.act_at
    fly(session, 90)
    [first, *_] = events(session, "maneuver")
    assert first.time < promised
    assert {event.level for event in events(session, "threat")} <= {"warning", "danger"}


def test_program_does_what_it_advised():
    session, _ = until_advised(dataclasses.replace(HEAD_ON, control=Control.ACT))
    fly(session, config.SILENCE_WARNING_S - 0.5)
    [suggestion] = last(session, Suggestions).suggestions
    fly(session, 0.5)
    [done] = events(session, "maneuver")
    assert done.maneuver.action is suggestion.options[0].maneuver.action


def test_program_waits_less_when_it_is_dangerous():
    session = Session(HEAD_ON)
    session.execute(do.Start())
    fly(session, 45)
    session.execute(do.SetControl(Control.ACT))
    fly(session, 0.5)
    [suggestion] = last(session, Suggestions).suggestions
    assert suggestion.act_at == 45.5 + config.SILENCE_DANGER_S
    session.execute(do.SetControl(Control.ADVISE))
    fly(session, 5)
    assert last(session, Suggestions).suggestions[0].act_at is None
    assert not events(session, "maneuver")


def test_declined_advice_comes_back_when_it_gets_worse():
    session, _ = until_advised(dataclasses.replace(HEAD_ON, control=Control.ACT))
    updates = session.execute(do.Decline("wing")).updates
    assert [one.suggestions for one in updates if isinstance(one, Suggestions)] == [()]
    updates = fly(session, 29.5)
    assert not [one for one in updates if isinstance(one, Suggestions)]  # відлік теж зупинено
    fly(session, 0.5)  # на 41,75 с почалася небезпека
    [suggestion] = last(session, Suggestions).suggestions
    assert suggestion.act_at == 42 + config.SILENCE_DANGER_S
    assert last(session, Threats).threats[0].level == "danger"


def test_declined_advice_comes_back_with_a_new_threat():
    session, _ = until_advised(HEAD_ON)
    session.execute(do.Decline("wing"))
    session.execute(do.Pause())
    session.execute(do.AddObstacle(ObstacleKind.TOWER, 0, 25 * 12 + 1200))
    [suggestion] = last(session, Suggestions).suggestions
    assert suggestion.id == "wing"
    session.execute(do.Undo())
    assert last(session, Suggestions).suggestions == ()


def test_other_maneuver_can_be_chosen():
    session, [suggestion] = until_advised(HEAD_ON)
    [down] = [one.maneuver for one in suggestion.options if one.maneuver.action is Action.DESCEND]
    session.execute(do.Follow("wing", down.action, down.amount))
    fly(session, 40)
    assert session.frame().aircraft[0].altitude == pytest.approx(110 - down.amount)
    assert last(session, Threats).threats == ()


def test_answer_can_be_impossible():
    def refused(command):
        with pytest.raises(Refused) as caught:
            session.execute(command)
        return caught.value.reason

    session = Session(HEAD_ON)
    assert refused(do.Follow("wing", Action.LEFT, 30)) is Refusal.NOT_FLYING
    session.execute(do.Start())
    assert refused(do.Follow("wing", Action.LEFT, 30)) is Refusal.NO_ADVICE
    assert refused(do.Decline("wing")) is Refusal.NO_ADVICE
    session, _ = until_advised(HEAD_ON)
    for action, amount in (
        (Action.HOVER, 0),  # крило не зависає
        (Action.LEFT, 0),
        (Action.LEFT, -30),
        (Action.RIGHT, 500),
        (Action.CLIMB, math.nan),
        (Action.DESCEND, -10),
        (Action.FASTER, 900),
        (Action.SLOWER, 1),
    ):
        assert refused(do.Follow("wing", action, amount)) is Refusal.CANNOT_MANEUVER
    assert refused(do.Follow("wing", Action.LEFT, 90, speed=99)) is Refusal.CANNOT_MANEUVER
    assert refused(do.Follow("plane", Action.LEFT, 30)) is Refusal.NO_ADVICE  # пілотованим не радимо
    assert not events(session, "maneuver")


def test_descent_never_goes_below_the_district():
    """Поки оператор думав, запас міг зменшитися: маневр обрізаємо, а не відмовляємо."""
    session, _ = until_advised(HEAD_ON)
    session.execute(do.Follow("wing", Action.DESCEND, 500))
    fly(session, 30)
    assert session.frame().aircraft[0].altitude == pytest.approx(config.MIN_ALTITUDE + config.MIN_ALTITUDE_MARGIN)


def test_advice_does_not_jump():
    """Поки оператор думає, порада майже не міняється."""
    for scenario in (HEAD_ON, CROSSING, TOWER):
        session, [suggestion] = until_advised(scenario)
        seen = [suggestion.options[0].maneuver]
        for update in fly(session, 25):
            if isinstance(update, Suggestions):
                seen.append(update.suggestions[0].options[0].maneuver)
        assert sum(a != b for a, b in zip(seen, seen[1:], strict=False)) <= 2


def test_rewind_brings_the_advice_back():
    session, _ = until_advised(DENSE)
    fly(session, 7)
    seen = last(session, Suggestions), last(session, Events)
    time = session.frame().time
    session.execute(do.Pause())
    follow(session, seen[0].suggestions[0])
    session.execute(do.Start())
    fly(session, 3)
    session.execute(do.Rewind(math.floor(time)))
    session.execute(do.Start())
    fly(session, time - math.floor(time))
    assert (last(session, Suggestions), last(session, Events)) == seen


def test_answer_on_pause_is_not_an_edit():
    session, [suggestion] = until_advised(HEAD_ON)
    session.execute(do.Pause())
    session.execute(do.ChangeAircraft("plane", name="Борт"))
    follow(session, suggestion)
    session.execute(do.Undo())  # ім'я повернулося, а маневр лишився
    assert session.scenario.aircraft[1].name is None
    assert last(session, Threats).threats == ()
    assert events(session, "maneuver")


def test_way_back_is_found_later_if_it_is_not_clear_yet():
    """Після повороту дрон летить уздовж заборонених зон: повернутися можна лише за останньою."""
    quad = Aircraft("quad", Kind.QUADCOPTER, 1, Place(0, 0, 70, 0), 14)
    zones = tuple(Obstacle(f"z{n}", ObstacleKind.ZONE, n, 0, 1000 + 200 * n, 170, 150) for n in range(12))
    session, [suggestion] = until_advised(Scenario((quad,), zones))
    follow(session, suggestion)
    fly(session, 30)
    assert not events(session, "return")
    fly(session, 300)
    assert len(events(session, "return")) == len(events(session, "maneuver"))
    assert session.frame().aircraft[0].x == pytest.approx(0, abs=1)
    assert {event.level for event in events(session, "threat")} == {"warning"}

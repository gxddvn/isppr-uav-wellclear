"""
Виконує команди й веде політ. Працює в одному потоці, тому команда ніколи не застає політ посеред кроку.

Сценарій — те, що зібрала людина. Політ — те, що з нього вийшло. На паузі можна правити і те, і те, але «Стоп»
повертає саме сценарій.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import count

from omyn.core import config, motion
from omyn.core.motion import Flight, Route
from omyn.core.world import NO_DISTRICTS, Districts, Ground, Place, Scenario, find_fault
from omyn.session import editor
from omyn.session.commands import (
    Command,
    Edit,
    MoveAircraft,
    Pause,
    Redo,
    Refusal,
    Refused,
    Rewind,
    SetControl,
    SetRate,
    Start,
    Step,
    Stop,
    Undo,
)
from omyn.session.history import SECOND, Edits, Moment, Past, Record
from omyn.session.updates import AircraftNow, Frame, Routes, Scene, State, Update


@dataclass(frozen=True, slots=True)
class Done:
    """Команду виконано."""

    updates: list[Update]
    created: str | None = None  # номер об'єкта, якого вона додала


class Session:
    def __init__(self, scenario: Scenario, districts: Districts = NO_DISTRICTS) -> None:
        self._rate = 1.0
        self.load(scenario, districts)

    def load(self, scenario: Scenario, districts: Districts = NO_DISTRICTS) -> None:
        """Інша сцена: попередній політ і все, що можна було скасувати, забуваються."""
        self._scenario = self._saved = scenario
        self._districts = districts
        self._ground = Ground(scenario, districts)
        self._flight = motion.begin(scenario, self._ground)
        self._state = State.STOPPED
        self._pause = 0  # номер зупинки, на якій стоїмо
        self._record = Record()
        self._edits = Edits()
        self._numbers = count(_last_number(scenario) + 1)
        self._told: Scene | None = None
        self._routes: dict[str, tuple[object, Route]] = {}  # шлях і з чого його складено

    @property
    def flying(self) -> bool:
        return self._state is State.FLYING

    @property
    def rate(self) -> float:
        return self._rate

    @property
    def scenario(self) -> Scenario:
        return self._scenario

    def saved(self) -> list[Update]:
        """Теперішній сценарій записано у файл."""
        self._saved = self._scenario
        return self._news()

    # --- команди ---
    def execute(self, command: Command) -> Done:
        """Виконує команду й каже, що змінилося. Не може — Refused, і все лишається, як було."""
        created = None
        match command:
            case Start():
                self._start()
            case Pause():
                if not self.flying:
                    raise Refused(Refusal.NOT_FLYING)
                self._state = State.PAUSED
            case Stop():
                self._stop()
            case Step():
                if self.flying:
                    raise Refused(Refusal.PAUSE_FIRST)
                self._start()
                for _ in range(SECOND):
                    self._step()
                self._state = State.PAUSED
            case SetRate(rate=rate):
                if rate not in config.RATES:
                    raise Refused(Refusal.NO_SUCH_RATE)
                self._rate = rate
            case Rewind(time=time):
                self._rewind(time)
            case Undo():
                self._bring_back(self._edits.can_undo, self._edits.back, Refusal.NOTHING_TO_UNDO)
            case Redo():
                self._bring_back(self._edits.can_redo, self._edits.forth, Refusal.NOTHING_TO_REDO)
            case SetControl(control=control) if self.flying:
                self._scenario = replace(self._scenario, control=control)
                self._edits.set_control(control)
            case _:
                created = self._edit(command)
        return Done([*self._news(), self.frame()], created)

    def advance(self) -> list[Update]:
        """Один крок політу. Знімок потім просять окремо: на великій швидкості він потрібен не щокроку."""
        self._step()
        return self._news()

    def hold(self) -> None:
        """Зупинити політ, що б не сталося: для помилок у самій програмі."""
        if self.flying:
            self._state = State.PAUSED

    # --- політ ---
    def _start(self) -> None:
        if self.flying:
            raise Refused(Refusal.ALREADY_FLYING)
        self._remember()  # після перемотки назад записане далі вже не станеться
        self._state = State.FLYING
        self._leave_pause()

    def _stop(self) -> None:
        self._state = State.STOPPED
        self._flight = motion.begin(self._scenario, self._ground)
        self._record = Record()
        self._leave_pause()

    def _step(self) -> None:
        self._flight = motion.advance(self._flight, self._ground)
        if self._flight.step % SECOND == 0:
            self._remember()

    def _remember(self) -> None:
        self._record.add(Moment(self._flight, self._scenario))

    def _leave_pause(self) -> None:
        self._pause += 1
        self._edits.fly_on()

    def _rewind(self, time: float) -> None:
        if self._flight.time > self._record.range[1] and self._state is not State.STOPPED:
            self._remember()  # щоб можна було повернутися саме сюди, а не на цілу секунду
        moment = self._record.at(time)
        if moment is None:
            raise Refused(Refusal.NO_SUCH_MOMENT, *self._record.range)
        self._state = State.PAUSED
        self._flight = motion.adapt(moment.flight, moment.scenario, self._scenario, self._ground)
        self._leave_pause()

    # --- правки ---
    def _edit(self, command: Edit) -> str | None:
        if self.flying:
            raise Refused(Refusal.PAUSE_FIRST)
        editor.require(self._scenario, self._districts, command)
        past = Past(self._scenario, self._flight, self._pause, only_flight=False)
        created = None
        if isinstance(command, MoveAircraft) and self._state is State.PAUSED:
            self._flight = self._with_moved(command)
            if self._flight.states() == past.flight.states():
                return None
            past = replace(past, only_flight=True)
        else:
            scenario, created = editor.edited(self._scenario, command, self._new_id)
            if scenario == self._scenario:
                return None
            self._change(scenario)
        self._edits.add(past)
        self._edited()
        return created

    def _change(self, scenario: Scenario) -> None:
        """Сценарій інший, політ пристосовується."""
        same_ground = self._stand_on(scenario)
        before, self._scenario = self._scenario, scenario
        if self._state is State.STOPPED:
            self._flight = motion.begin(scenario, self._ground, self._flight if same_ground else None)
        else:
            self._flight = motion.adapt(self._flight, before, scenario, self._ground)

    def _stand_on(self, scenario: Scenario) -> bool:
        """Мінімальні висоти нового сценарію. Каже, чи вони ті самі, що були."""
        if same := Ground.same(self._scenario, scenario):
            return same
        self._ground = Ground(scenario, self._districts)
        return same

    def _with_moved(self, command: MoveAircraft) -> Flight:
        """Апарат стоїть деінде лише в цьому польоті. Маневр, який він виконував, забуто: людина вирішила інакше."""
        time, aircraft = self._flight.time, editor.find_aircraft(self._scenario, command.id)
        flying = []
        for one in self._flight.flying:
            if one.aircraft.id == command.id:
                now = one.track.state(time)
                place = editor.moved(Place(now.x, now.y, now.altitude, now.course), command)
                if fault := find_fault(Scenario(aircraft=(replace(aircraft, start=place),))):
                    raise Refused.because(fault)
                now = replace(now, x=place.x, y=place.y, altitude=place.altitude, course=place.course % 360)
                one = motion.replan(one, time, self._ground, now=now)
            flying.append(one)
        return Flight(self._flight.step, tuple(flying))

    def _bring_back(self, possible: bool, take: Callable[[Scenario, Flight, int], Past], refusal: Refusal) -> None:
        if self.flying:
            raise Refused(Refusal.PAUSE_FIRST)
        if not possible:
            raise Refused(refusal)
        past = take(self._scenario, self._flight, self._pause)
        if past.pause == self._pause:
            self._stand_on(past.scenario)
            self._scenario, self._flight = past.scenario, past.flight
        else:
            self._change(past.scenario)
        self._edited()

    def _edited(self) -> None:
        """Після правки політ піде інакше: записане далі за цю мить уже не станеться."""
        if self._state is State.PAUSED:
            self._remember()

    def _new_id(self, letter: str) -> str:
        return f"{letter}{next(self._numbers)}"

    # --- що розповісти ---
    def everything(self) -> list[Update]:
        """Усе, що треба знати сторінці, яка щойно відкрилася."""
        self._told = None
        self._routes.clear()
        return [*self._news(), self.frame()]

    def frame(self) -> Frame:
        """Знімок для сторінки. Міліметрів вистачає, а повідомлення втричі коротше."""
        since, till = self._record.range
        states, floors = self._flight.states(), self._flight.floors(self._ground)
        return Frame(
            time=round(self._flight.time, 2),
            state=self._state,
            rate=self._rate,
            since=round(since, 2),
            till=round(max(till, self._flight.time), 2),
            aircraft=tuple(
                AircraftNow(
                    id=one.aircraft.id,
                    x=round(now.x, 3),
                    y=round(now.y, 3),
                    altitude=round(now.altitude, 3),
                    min_altitude=lowest,
                    course=round(now.course, 3),
                    speed=round(now.speed, 2),
                )
                for one, now, lowest in zip(self._flight.flying, states, floors, strict=True)
            ),
        )

    def _news(self) -> list[Update]:
        """Те, що змінилося, відколи розповідали востаннє."""
        news: list[Update] = []
        scene = Scene(self._scenario, self._edits.can_undo, self._edits.can_redo, self._scenario != self._saved)
        if scene != self._told:
            self._told = scene
            news.append(scene)
        if self._lay_out():
            news.append(Routes(tuple(route for _, route in self._routes.values())))
        return news

    def _lay_out(self) -> bool:
        """Складає шляхи тим, хто летітиме інакше. Каже, чи є нові."""
        routes, changed = {}, len(self._routes) != len(self._flight.flying)
        for one in self._flight.flying:
            made_of = one, self._scenario.obstacles, self._ground
            known = self._routes.get(one.aircraft.id)
            if known is None or known[0] != made_of:
                route = motion.lay_out(one, self._flight.time, self._ground, self._scenario.obstacles)
                known, changed = (made_of, route), True
            routes[one.aircraft.id] = known
        self._routes = routes
        return changed


def _last_number(scenario: Scenario) -> int:
    """Найбільше число в номерах об'єктів: нові почнуться після нього й ніколи з ними не збіжаться."""
    ids = [one.id for one in scenario.aircraft] + [one.id for one in scenario.obstacles]
    return max((int("0" + "".join(filter(str.isdecimal, id))[-9:]) for id in ids), default=0)

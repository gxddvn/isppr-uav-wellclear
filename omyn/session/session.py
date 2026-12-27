"""
Виконує команди й веде політ. Працює в одному потоці, тому команда ніколи не застає політ посеред кроку.

Сценарій — те, що зібрала людина. Політ — те, що з нього вийшло. На паузі можна правити і те, і те, але «Стоп»
повертає саме сценарій.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import count

from omyn.core import config, motion
from omyn.core.motion import Flight, Maneuver
from omyn.core.world import NO_DISTRICTS, Districts, Ground, Place, Scenario, find_fault
from omyn.session import editor, news
from omyn.session.commands import (
    Command,
    Decline,
    Edit,
    Follow,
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
from omyn.session.decisions import ADVISE_EVERY, decide, decline, follow
from omyn.session.history import SECOND, Edits, Moment, Past, Record
from omyn.session.news import News
from omyn.session.situation import Situation
from omyn.session.updates import Frame, Scene, State, Update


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
        self._now = Situation(motion.begin(scenario, self._ground))
        self._state = State.STOPPED
        self._pause = 0  # номер зупинки, на якій стоїмо
        self._record = Record()
        self._edits = Edits()
        self._numbers = count(_last_number(scenario) + 1)
        self._told = News()

    def learn(self, districts: Districts) -> list[Update]:
        """Карту міста завантажили, коли сцена вже відкрита. Правки й політ лишаються, а висоти районів тепер діють."""
        self._districts = districts
        self._ground = Ground(self._scenario, districts)
        self._record.districts_were_unknown()
        self._leave_pause()  # «Скасувати» не має повернути політ, який цих висот не знав
        if self._state is State.STOPPED:
            self._now = Situation(motion.begin(self._scenario, self._ground))
        else:
            self._adapt(replace(self._scenario, districts={}))
            self._edited()
        return [*self._news(), self.frame()]

    @property
    def flying(self) -> bool:
        return self._state is State.FLYING

    @property
    def rate(self) -> float:
        return self._rate

    @property
    def scenario(self) -> Scenario:
        return self._scenario

    @property
    def unsaved(self) -> bool:
        """Чи відрізняється сценарій від того, що у файлі."""
        return self._scenario != self._saved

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
            case Follow() | Decline():
                self._answer(command)
            case Undo():
                self._bring_back(self._edits.can_undo, self._edits.back, Refusal.NOTHING_TO_UNDO)
            case Redo():
                self._bring_back(self._edits.can_redo, self._edits.forth, Refusal.NOTHING_TO_REDO)
            case SetControl(control=control) if self.flying:
                self._scenario = replace(self._scenario, control=control)
                self._edits.set_control(self._scenario)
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
        if self._state is State.STOPPED:
            self._now = self._decided(self._now.look(self._scenario))
        self._remember()  # після перемотки назад записане далі вже не станеться
        self._state = State.FLYING
        self._leave_pause()

    def _stop(self) -> None:
        self._state = State.STOPPED
        self._now = Situation(motion.begin(self._scenario, self._ground))
        self._record = Record()
        self._leave_pause()

    def _step(self) -> None:
        self._now = self._now.fly_to(motion.advance(self._now.flight, self._ground), self._scenario)
        if self._now.flight.step % ADVISE_EVERY == 0:
            self._now = decide(self._now, self._scenario, self._ground)
        if self._now.flight.step % SECOND == 0:
            self._remember()

    def _answer(self, command: Follow | Decline) -> None:
        """Відповідь на пораду: у польоті або на паузі."""
        if self._state is State.STOPPED:
            raise Refused(Refusal.NOT_FLYING)
        if isinstance(command, Decline):
            self._now = decline(self._now, command.id)
        else:
            maneuver = Maneuver(command.action, command.amount, command.speed)
            self._now = follow(self._now, self._scenario, self._ground, command.id, maneuver)
        if self._state is State.PAUSED:
            self._remember()  # записане далі вже не станеться
            self._leave_pause()  # «Скасувати» повертає правки сценарію, а не рішення оператора

    def _remember(self) -> None:
        self._record.add(Moment(self._now, self._scenario))

    def _leave_pause(self) -> None:
        self._pause += 1
        self._edits.fly_on()

    def _rewind(self, time: float) -> None:
        if self._now.flight.time > self._record.range[1] and self._state is not State.STOPPED:
            self._remember()  # щоб можна було повернутися саме сюди, а не на цілу секунду
        moment = self._record.at(time)
        if moment is None:
            raise Refused(Refusal.NO_SUCH_MOMENT, *self._record.range)
        self._state = State.PAUSED
        self._now = moment.now
        if moment.scenario != self._scenario:
            self._adapt(moment.scenario)
        self._leave_pause()

    # --- правки ---
    def _edit(self, command: Edit) -> str | None:
        if self.flying:
            raise Refused(Refusal.PAUSE_FIRST)
        editor.require(self._scenario, self._districts, command)
        past = Past(self._scenario, self._now, self._pause, only_flight=False)
        created = None
        if isinstance(command, MoveAircraft) and self._state is State.PAUSED:
            flight = self._with_moved(command)
            if flight.states() == past.now.flight.states():
                return None
            self._now = self._decided(replace(self._now, flight=flight).look_anew(self._scenario))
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
            self._now = Situation(motion.begin(scenario, self._ground, self._now.flight if same_ground else None))
        else:
            self._adapt(before)

    def _adapt(self, before: Scenario) -> None:
        flight = motion.adapt(self._now.flight, before, self._scenario, self._ground)
        self._now = self._decided(replace(self._now, flight=flight).look_anew(self._scenario))

    def _decided(self, now: Situation) -> Situation:
        """Поради тому, що щойно змінилося не від польоту."""
        return decide(now, self._scenario, self._ground, all_at_once=True)

    def _stand_on(self, scenario: Scenario) -> bool:
        """Мінімальні висоти нового сценарію. Каже, чи вони ті самі, що були."""
        same = Ground.same(self._scenario, scenario)
        if not same:
            self._ground = Ground(scenario, self._districts)
        return same

    def _with_moved(self, command: MoveAircraft) -> Flight:
        """Апарат стоїть деінде лише в цьому польоті. Маневр, який він виконував, забуто: людина вирішила інакше."""
        flight, aircraft = self._now.flight, editor.find_aircraft(self._scenario, command.id)
        flying = []
        for one in flight.flying:
            if one.aircraft.id == command.id:
                now = one.track.state(flight.time)
                place = editor.moved(Place(now.x, now.y, now.altitude, now.course), command)
                if fault := find_fault(Scenario(aircraft=(replace(aircraft, start=place),))):
                    raise Refused.because(fault)
                now = replace(now, x=place.x, y=place.y, altitude=place.altitude, course=place.course % 360)
                one = motion.replan(one, flight.time, self._ground, now=now)
            flying.append(one)
        return Flight(flight.step, tuple(flying))

    def _bring_back(self, possible: bool, take: Callable[[Scenario, Situation, int], Past], refusal: Refusal) -> None:
        if self.flying:
            raise Refused(Refusal.PAUSE_FIRST)
        if not possible:
            raise Refused(refusal)
        past = take(self._scenario, self._now, self._pause)
        if past.pause == self._pause:
            self._stand_on(past.scenario)
            self._scenario, self._now = past.scenario, past.now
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
        self._told = News()
        return [*self._news(), self.frame()]

    def frame(self) -> Frame:
        since, till = self._record.range
        return news.frame(self._now, self._ground, self._state, self._rate, since, max(till, self._now.flight.time))

    def _news(self) -> list[Update]:
        """Те, що змінилося, відколи розповідали востаннє."""
        scene = Scene(self._scenario, self._edits.can_undo, self._edits.can_redo, self.unsaved)
        return self._told.since_last(scene, self._now, self._ground)


def _last_number(scenario: Scenario) -> int:
    """Найбільше число в номерах об'єктів: нові почнуться після нього й ніколи з ними не збіжаться."""
    ids = [one.id for one in scenario.aircraft] + [one.id for one in scenario.obstacles]
    return max((int("0" + "".join(filter(str.isdecimal, id))[-9:]) for id in ids), default=0)

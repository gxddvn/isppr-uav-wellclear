"""Виконує команди й веде політ. Працює в одному потоці, тому команда ніколи не застає політ посеред кроку."""

from omyn.core import motion
from omyn.core.motion import Flight
from omyn.core.world import Scenario
from omyn.session.commands import Command, Mark, Pause, Refusal, Refused, Start, Stop
from omyn.session.updates import AircraftNow, Frame, Marked, Scene, State, Update


class Session:
    def __init__(self, scenario: Scenario) -> None:
        self._scenario = scenario
        self._flight = Flight.begin(scenario)
        self._state = State.STOPPED

    @property
    def flying(self) -> bool:
        return self._state is State.FLYING

    def execute(self, command: Command) -> list[Update]:
        """Виконує команду й каже, що змінилося. Не може — Refused, і все лишається, як було."""
        match command:
            case Start():
                if self.flying:
                    raise Refused(Refusal.ALREADY_FLYING)
                self._state = State.FLYING
            case Pause():
                if not self.flying:
                    raise Refused(Refusal.NOT_FLYING)
                self._state = State.PAUSED
            case Stop():
                self._flight = Flight.begin(self._scenario)
                self._state = State.STOPPED
            case Mark(aircraft=id):
                if all(aircraft.id != id for aircraft in self._scenario.aircraft):
                    raise Refused(Refusal.NO_SUCH_AIRCRAFT)
                return [Marked(aircraft=id, time=round(self._flight.time, 2))]
        return [self.frame()]

    def advance(self) -> Frame:
        """Один крок політу."""
        self._flight = motion.advance(self._scenario, self._flight)
        return self.frame()

    def hold(self) -> None:
        """Зупинити політ, що б не сталося: для помилок у самій програмі."""
        if self.flying:
            self._state = State.PAUSED

    def scene(self) -> Scene:
        return Scene(aircraft=self._scenario.aircraft)

    def frame(self) -> Frame:
        """Знімок для сторінки. Міліметрів вистачає, а повідомлення втричі коротше."""
        aircraft = (
            AircraftNow(
                id=aircraft.id,
                x=round(place.x, 3),
                y=round(place.y, 3),
                altitude=round(place.altitude, 3),
                course=round(place.course, 3),
                speed=aircraft.speed,
            )
            for aircraft, place in zip(self._scenario.aircraft, self._flight.places, strict=True)
        )
        return Frame(time=round(self._flight.time, 2), state=self._state, aircraft=tuple(aircraft))

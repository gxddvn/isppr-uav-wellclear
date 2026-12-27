"""
Зразки повідомлень: справжній записаний політ і по одній команді кожного виду.

Обидві мови перевіряють себе на тих самих зразках: Python їх читає, TypeScript звіряє з типами.
Записаний політ ще й показує сторінку у звичайному браузері, без програми.
"""

from omyn.contract.messages import (
    PAGE,
    CancelDownload,
    ChangeSettings,
    CitiesFound,
    CitiesNow,
    DeskCommand,
    DistrictName,
    Download,
    DownloadCity,
    FindCity,
    FoundCity,
    Hello,
    Leave,
    Leaving,
    NewScene,
    Open,
    OpenDemo,
    OpenFile,
    OpenOutside,
    Outside,
    PageMessage,
    Problem,
    ProblemCode,
    ProgramMessage,
    ProjectNow,
    ReadyCity,
    RemoveCity,
    Reply,
    SaveFile,
    SettingsNow,
)
from omyn.contract.messages import write_program as write
from omyn.contract.typescript import HEADER
from omyn.core.motion import Action
from omyn.core.world import Aircraft, AtEnd, Control, FaultCode, Kind, ObstacleKind, Place, Scenario, Waypoint
from omyn.data import KYIV
from omyn.data.cities import CityProblem, Stage
from omyn.data.demos import Demo
from omyn.data.settings import Language, Theme
from omyn.session import Command, Frame, Refusal, Session
from omyn.session import commands as do

STEPS = 100  # 5 секунд польоту


def two_drones() -> Scenario:
    """Два дрони облітають свої точки на різній висоті. Увесь політ видно й у малому, майже квадратному вікні."""
    square = (Waypoint(-250, 250, 60), Waypoint(0, 250, 80), Waypoint(0, 0, 60))
    triangle = (Waypoint(-20, 300, 120), Waypoint(-350, 100, 100))
    return Scenario(
        aircraft=(
            Aircraft("a1", Kind.QUADCOPTER, 1, Place(-250, 0, 60, 0), speed=15, route=square, at_end=AtEnd.REPEAT),
            Aircraft("a2", Kind.WING, 1, Place(-20, -100, 100, 0), speed=25, route=triangle, at_end=AtEnd.REPEAT),
        ),
        city=KYIV,
    )


def commands() -> list[PageMessage]:
    asked: list[Open | DeskCommand | Command] = [
        Open(),
        do.Start(),
        do.Pause(),
        do.Step(),
        do.SetRate(rate=2),
        do.Rewind(time=1),
        do.Stop(),
        do.Follow(id="a1", action=Action.RIGHT, amount=30),
        do.Decline(id="a1"),
        do.AddAircraft(kind=Kind.PLANE, x=900, y=-400, course=270),
        do.AddObstacle(kind=ObstacleKind.TOWER, x=-120, y=130),
        do.MoveAircraft(id="a1", x=-260, y=10, altitude=70),
        do.ChangeAircraft(id="a1", speed=12, at_end=AtEnd.HOVER, name="Розвідник"),
        do.SetRoute(id="a1", route=(Waypoint(0, 250, 80), Waypoint(200, 0, 60, speed=8))),
        do.ChangeObstacle(id="o4", top=120, radius=8),
        do.Copy(id="a2"),
        do.Remove(id="a2"),
        do.SetMinAltitude(altitude=40),
        do.SetControl(control=Control.ACT),
        do.Undo(),
        do.Redo(),
        ChangeSettings(theme=Theme.BLUE),
        FindCity(text="Криворівня"),
        DownloadCity(id="node/337511"),
        CancelDownload(),
        RemoveCity(id="node/337511"),
        NewScene(),
        NewScene(city="relation/421866"),
        OpenDemo(demo=Demo.DENSE),
        OpenFile(lose=True),
        SaveFile(),
        OpenOutside(Outside.LICENSES),
        Leave(),
    ]
    return [PageMessage(number=number, command=command) for number, command in enumerate(asked, start=1)]


def flight() -> list[Frame]:
    """Знімки одного польоту, від старту."""
    session = Session(two_drones())
    session.execute(do.Start())
    frames = [session.frame()]
    for _ in range(STEPS):
        session.advance()
        frames.append(session.frame())
    return frames


def others() -> list[ProgramMessage]:
    """Решта повідомлень, хоча б по одному кожного виду."""
    session = Session(two_drones())
    session.execute(do.AddObstacle(ObstacleKind.TOWER, -250, 200))  # щоб була загроза
    session.execute(do.Step())
    updates = session.everything()
    kyiv = ReadyCity(KYIV.id, KYIV.name, "Kyiv", "Україна", 5.9, shipped=True)
    village = ReadyCity("node/337511", "Криворівня", None, "Івано-Франківська область, Україна", 0.1, shipped=False)
    return [
        Hello("1.0.0"),
        SettingsNow(Language.UK, Theme.LIGHT, Control.ADVISE),
        CitiesNow((kyiv, village)),
        ProjectNow("Над Подолом", 1, (DistrictName("relation/1", "Подільський район", "Podilskyi District"),)),
        CitiesFound("Криворівня", (FoundCity(village.id, village.name, village.region),)),
        CitiesFound("Криво", (), CityProblem.NO_INTERNET),
        Download(village.id, village.name, Stage.LOAD, 1.5),
        Leaving(),
        *(update for update in updates if not isinstance(update, Frame)),
        Reply(number=1),
        Reply(number=2, refused=Refusal.NOT_FLYING),
        Reply(number=3, refused=FaultCode.BAD_SPEED, least=0, most=21),
        Reply(number=4, created="a3"),
        Problem(code=ProblemCode.INTERNAL),
    ]


def samples() -> str:
    """Файл ui/link/samples.ts."""
    return "\n".join(
        [
            HEADER,
            'import type { Frame, PageMessage, ProgramMessage } from "./contract";\n',
            _list("commands", "PageMessage", [PAGE.dump_json(command).decode() for command in commands()]),
            _list("messages", "ProgramMessage", [write(message) for message in others()]),
            _list("flight", "Frame", [write(message) for message in flight()]),
        ]
    )


def _list(name: str, kind: str, items: list[str]) -> str:
    return "\n".join([f"export const {name}: readonly {kind}[] = [", *(f"  {item}," for item in items), "];\n"])

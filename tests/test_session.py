import pytest

from omyn.data import first_scenario
from omyn.session import Mark, Marked, Pause, Refusal, Refused, Session, Start, State, Stop


@pytest.fixture
def session():
    return Session(first_scenario())


def test_same_scenario_gives_the_same_flight():
    def flight():
        session = Session(first_scenario())
        session.execute(Start())
        return [session.advance() for _ in range(200)]

    assert flight() == flight()


def test_stop_returns_everything_to_the_start(session):
    before = session.frame()
    session.execute(Start())
    for _ in range(50):
        session.advance()
    assert session.frame().aircraft != before.aircraft
    assert session.execute(Stop()) == [before]


def test_pause_keeps_the_moment(session):
    session.execute(Start())
    session.advance()
    [paused] = session.execute(Pause())
    assert (paused.state, paused.time) == (State.PAUSED, 0.05)
    [continued] = session.execute(Start())
    assert (continued.state, continued.time) == (State.FLYING, 0.05)


@pytest.mark.parametrize(
    ("before", "command", "reason"),
    [
        ([], Pause(), Refusal.NOT_FLYING),
        ([Start()], Start(), Refusal.ALREADY_FLYING),
        ([], Mark(aircraft="nobody"), Refusal.NO_SUCH_AIRCRAFT),
    ],
)
def test_refused_command_changes_nothing(session, before, command, reason):
    for earlier in before:
        session.execute(earlier)
    frame = session.frame()
    with pytest.raises(Refused) as refused:
        session.execute(command)
    assert refused.value.reason is reason
    assert session.frame() == frame


def test_click_is_answered_with_the_same_aircraft(session):
    assert session.execute(Mark(aircraft="a2")) == [Marked(aircraft="a2", time=0)]

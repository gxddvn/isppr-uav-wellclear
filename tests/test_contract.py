import json

import pytest

from omyn.contract import read_page, write_program
from omyn.contract.__main__ import files
from omyn.contract.messages import PAGE
from omyn.contract.samples import commands, flight, others


def test_page_files_match_python():
    """Змінили повідомлення — перезапиши файли: uv run python -m omyn.contract."""
    for path, text in files().items():
        assert path.read_text(encoding="utf-8") == text, f"{path.name} застарів"


def test_every_command_survives_the_road():
    for message in commands():
        assert read_page(PAGE.dump_json(message).decode()) == message


def test_samples_show_every_message():
    def kinds(union) -> set[str]:
        return {kind.__dataclass_fields__["type"].default for kind in union}

    from omyn.contract.messages import PageMessage, ProgramMessage

    asked = PageMessage.__dataclass_fields__["command"].type.__origin__.__args__
    assert {message.command.type for message in commands()} == kinds(asked)
    assert {message.type for message in [*others(), flight()[0]]} == kinds(ProgramMessage.__args__)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "{}",
        "не json",
        '{"number": 1, "command": {"type": "explode"}}',
        '{"number": 1, "command": {"type": "remove"}}',
        '{"command": {"type": "start"}}',
    ],
)
def test_nonsense_is_not_a_command(text):
    with pytest.raises(ValueError):
        read_page(text)


def test_frame_is_short():
    """20 разів за секунду на 50 апаратів: повідомлення має лишатися малим."""
    frame = flight()[50]
    assert len(write_program(frame)) / len(frame.aircraft) < 150
    assert json.loads(write_program(frame))["type"] == "frame"

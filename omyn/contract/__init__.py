"""Повідомлення між програмою і сторінкою. Описані один раз тут, типи для TypeScript створює typescript.py."""

from omyn.contract.messages import (
    CONTRACT_VERSION,
    Hello,
    Open,
    PageMessage,
    Problem,
    ProblemCode,
    ProgramMessage,
    Reply,
    read_page,
    write_program,
)

__all__ = [
    "CONTRACT_VERSION",
    "Hello",
    "Open",
    "PageMessage",
    "Problem",
    "ProblemCode",
    "ProgramMessage",
    "Reply",
    "read_page",
    "write_program",
]

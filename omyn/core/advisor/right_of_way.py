"""
Правила польотів: хто кому поступається і в який бік.

ICAO, додаток 2, пункт 3.2.2, і той самий текст у Європі, SERA.3210:
https://www.legislation.gov.uk/eur/2012/923/annex/adopted

    лоб у лоб   обидва повертають праворуч;
    обгін       хто обганяє, той обходить праворуч, а хто попереду, той летить як летів;
    перетин     поступається той, у кого інший праворуч. Він не проходить попереду, а над і під іншим — лише з
                безпечною відстанню. Менше за Well Clear ми не радимо ніколи, тому висоту тут не обмежуємо.

Дрон поступається літакові й гелікоптеру завжди, хоч би з якого боку вони були: регламент ЄС 2019/947,
UAS.OPEN.060(2)(b), https://www.legislation.gov.uk/eur/2019/947/annex/part/A/adopted.
"""

import math
from enum import StrEnum

from omyn.core.encounter import Meeting
from omyn.core.motion import Action, State


class Rule(StrEnum):
    HEAD_ON = "head_on"
    OVERTAKE = "overtake"  # обганяє він
    GIVE_WAY_RIGHT = "give_way_right"  # інший наближається справа
    GIVE_WAY_LEFT = "give_way_left"  # інший наближається зліва, але в ньому люди

    def allows(self, action: Action) -> bool:
        match self:
            case Rule.HEAD_ON | Rule.OVERTAKE:
                return action is Action.RIGHT
            case Rule.GIVE_WAY_RIGHT:
                return action not in (Action.LEFT, Action.FASTER)
            case Rule.GIVE_WAY_LEFT:
                return action not in (Action.RIGHT, Action.FASTER)


def rule_for(meeting: Meeting, me: State, other: State, manned: bool) -> Rule | None:
    """
    Що правила вимагають від дрона. Обидва — в найближчій точці, manned — чи є в іншому люди. None — нічого: він має
    перевагу, а перешкода й той, хто висить, правил не знають.
    """
    if not me.speed or not other.speed:
        return None
    aside = math.radians(other.course - me.course)
    match meeting:
        case Meeting.HEAD_ON:
            return Rule.HEAD_ON
        case Meeting.OVERTAKING:
            return Rule.OVERTAKE if me.speed > other.speed * math.cos(aside) else None
        case Meeting.CROSSING if math.sin(aside) < 0:  # летить справа наліво
            return Rule.GIVE_WAY_RIGHT
        case Meeting.CROSSING if manned:
            return Rule.GIVE_WAY_LEFT
    return None

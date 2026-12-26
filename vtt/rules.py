import re
from secrets import randbelow


FULL_SLOTS = (
    "2", "3", "42", "43", "432", "433", "4331", "4332", "43331", "43332",
    "433321", "433321", "4333211", "4333211", "43332111", "43332111",
    "433321111", "433331111", "433332111", "433332211",
)
HALF_SLOTS = ("", "2", "3", "3", "42", "42", "43", "43", "432", "432",
              "433", "433", "4331", "4331", "4332", "4332", "43331", "43331", "43332", "43332")
FULL_CASTERS = {"bard", "cleric", "druid", "sorcerer", "wizard"}
HALF_CASTERS = {"paladin", "ranger"}
HIT_DICE = {
    "barbarian": 12, "bard": 8, "cleric": 8, "druid": 8, "fighter": 10, "monk": 8,
    "paladin": 10, "ranger": 10, "rogue": 8, "sorcerer": 6, "warlock": 8, "wizard": 6,
    # The legacy catalog stores this subclass alongside its base class.
    "wizard (bladesinger)": 6,
}
CLASS_ALIASES = {
    "barbar": "barbarian", "barbarin": "barbarian", "barde": "bard", "bardin": "bard",
    "kleriker": "cleric", "klerikerin": "cleric", "druide": "druid", "druidin": "druid",
    "kämpfer": "fighter", "kämpferin": "fighter", "mönch": "monk", "nonne": "monk",
    "paladin": "paladin", "paladina": "paladin", "waldläufer": "ranger", "waldläuferin": "ranger",
    "rouge": "rogue", "schurke": "rogue", "schurkin": "rogue", "zauberer": "sorcerer", "zauberin": "sorcerer",
    "hexenmeister": "warlock", "hexenmeisterin": "warlock", "magier": "wizard", "magierin": "wizard",
}
CONDITIONS = {
    "blinded", "charmed", "deafened", "frightened", "grappled", "incapacitated", "invisible",
    "paralyzed", "petrified", "poisoned", "prone", "restrained", "stunned", "unconscious",
}
DICE_EXPRESSION = re.compile(r"([0-9]{0,2})d(4|6|8|10|12|20|100)([+-][0-9]{1,2})?", re.IGNORECASE | re.ASCII)


def ability_modifier(score: int) -> int:
    return (score - 10) // 2


def hp_in_range(current: int, maximum: int) -> bool:
    return maximum > 0 and 0 <= current <= maximum


def class_key(class_name: str | None) -> str:
    key = (class_name or "").strip().casefold()
    return CLASS_ALIASES.get(key, key)


def default_slots(class_name: str | None, level: int | None) -> list[int]:
    name = class_key(class_name)
    if not level or not 1 <= level <= 20:
        return [0] * 9
    pattern = ""
    if name in FULL_CASTERS:
        pattern = FULL_SLOTS[level - 1]
    elif name in HALF_CASTERS:
        pattern = HALF_SLOTS[level - 1]
    return [int(value) for value in pattern.ljust(9, "0")]


def roll_expression(expression: str) -> dict:
    match = DICE_EXPRESSION.fullmatch(expression)
    if match is None or not 1 <= (count := int(match[1] or "1")) <= 20:
        raise ValueError("Invalid dice expression")
    sides, modifier = int(match[2]), int(match[3] or "0")
    rolls = [roll_die(sides) for _ in range(count)]
    return {"expression": expression.lower(), "rolls": rolls, "modifier": modifier, "total": sum(rolls) + modifier}


def roll_die(sides: int) -> int:
    return randbelow(sides) + 1

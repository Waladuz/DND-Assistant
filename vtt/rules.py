import re
from secrets import randbelow


ABILITIES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
SKILL_ABILITIES = {
    "acrobatics": "dexterity", "animal_handling": "wisdom", "arcana": "intelligence", "athletics": "strength",
    "deception": "charisma", "history": "intelligence", "insight": "wisdom", "intimidation": "charisma",
    "investigation": "intelligence", "medicine": "wisdom", "nature": "intelligence", "perception": "wisdom",
    "performance": "charisma", "persuasion": "charisma", "religion": "intelligence",
    "sleight_of_hand": "dexterity", "stealth": "dexterity", "survival": "wisdom",
}
SKILLS = frozenset(SKILL_ABILITIES)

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
    "artificer": 8, "barbarian": 12, "bard": 8, "cleric": 8, "druid": 8, "fighter": 10, "monk": 8,
    "paladin": 10, "ranger": 10, "rogue": 8, "sorcerer": 6, "warlock": 8, "wizard": 6,
    # The legacy catalog stores this subclass alongside its base class.
    "wizard (bladesinger)": 6,
}
CLASS_ALIASES = {
    "magieschmied": "artificer", "magieschmiedin": "artificer",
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


def default_slots(class_name: str | None, level: int | None, *, first_level_half_slots: bool = False) -> list[int]:
    name = class_key(class_name)
    if not level or not 1 <= level <= 20:
        return [0] * 9
    pattern = ""
    if name in FULL_CASTERS:
        pattern = FULL_SLOTS[level - 1]
    elif name in HALF_CASTERS or name == "artificer":
        pattern = "2" if level == 1 and (first_level_half_slots or name == "artificer") else HALF_SLOTS[level - 1]
    return [int(value) for value in pattern.ljust(9, "0")]


def dice_terms(expression: str) -> tuple[int, int, int]:
    match = DICE_EXPRESSION.fullmatch(expression)
    if match is None or not 1 <= (count := int(match[1] or "1")) <= 20:
        raise ValueError("Invalid dice expression")
    return count, int(match[2]), int(match[3] or "0")


def damage_expression(value) -> str:
    if not isinstance(value, str) or len(value) > 16:
        raise ValueError("Invalid damage expression")
    expression = value.strip().lower()
    if re.fullmatch(r"[0-9]{1,4}", expression) is None:
        dice_terms(expression)
    return expression


def roll_expression(expression: str, *, critical: bool = False) -> dict:
    count, sides, modifier = dice_terms(expression)
    if critical:
        count *= 2
    rolls = [roll_die(sides) for _ in range(count)]
    return {"expression": expression.lower(), "rolls": rolls, "modifier": modifier, "total": sum(rolls) + modifier}


def roll_damage(expression: str, *, critical: bool = False) -> dict:
    if expression.isdecimal():
        fixed = int(expression)
        return {"expression": expression, "rolls": [], "modifier": fixed, "total": fixed}
    return roll_expression(expression, critical=critical)


def attack_roll(bonus: int, armor_class: int, damage_expression: str) -> dict:
    die = roll_die(20)
    total = die + bonus
    hit = die == 20 or (die != 1 and total >= armor_class)
    critical = die == 20
    damage = roll_damage(damage_expression, critical=critical) if hit else None
    if damage is not None:
        damage["total"] = max(0, damage["total"])
    return {"hitRoll": {"die": die, "bonus": bonus, "total": total},
            "outcome": "critical" if critical else "hit" if hit else "miss", "damage": damage}


def roll_die(sides: int) -> int:
    return randbelow(sides) + 1

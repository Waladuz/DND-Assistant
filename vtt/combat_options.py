import re

from . import rules
from .models import Character, ItemDefinition, SpellDefinition
from .progression import proficiency_bonus

DAMAGE_TYPES = {
    "acid", "bludgeoning", "cold", "fire", "force", "lightning", "necrotic", "piercing", "poison",
    "psychic", "radiant", "slashing", "thunder",
}
CASTING_ABILITIES = {
    "artificer": "intelligence", "wizard": "intelligence",
    "cleric": "wisdom", "druid": "wisdom", "ranger": "wisdom",
    "bard": "charisma", "paladin": "charisma", "sorcerer": "charisma", "warlock": "charisma",
}


def damage_expression(value) -> str:
    if not isinstance(value, str) or len(value) > 16:
        raise ValueError("Invalid damage expression")
    expression = value.strip().lower()
    if re.fullmatch(r"[0-9]{1,4}", expression) is None:
        rules.dice_terms(expression)
    return expression


def manual_option(identifier: str, name: str, kind: str, revision: int, *,
                  reach: int | None = None, can_roll: bool = False, bonus: int | None = None) -> dict:
    return {"id": identifier, "name": name, "kind": kind, "revision": revision, "available": True,
            "mode": "manual", "attackBonus": bonus, "damage": None, "rangeCells": reach, "canEnterRoll": can_roll}


def grid_reach(feet) -> int | None:
    if type(feet) is int and 1 <= feet <= 5120:
        return max(1, feet // 5)
    return None


def weapon_options(character: Character, item: ItemDefinition, modifiers: dict[str, int]) -> list[dict]:
    data = item.combat_data or {}
    ranged = data.get("mode") in ("ranged", "far")
    finesse = data.get("finesse") in ("x", 1)
    primary = modifiers.get("dexterity" if ranged else "strength")
    if finesse:
        primary = max((value for key, value in modifiers.items() if key in ("strength", "dexterity")), default=None)
    proficiency = proficiency_bonus(character.level)
    bonus = primary + proficiency if primary is not None and proficiency is not None else None
    raw_damage = data.get("damage")
    try:
        damage = damage_expression(str(raw_damage) if type(raw_damage) is int else raw_damage)
    except ValueError:
        damage = None
    if damage is not None and primary is not None:
        if damage.isdecimal():
            damage = str(max(0, int(damage) + primary))
        else:
            count, sides, modifier = rules.dice_terms(damage)
            modifier += primary
            damage = f"{count}d{sides}" + (f"{modifier:+}" if modifier else "")
    elif primary is None:
        damage = None

    range_cells = grid_reach(data.get("range"))
    melee_cells = 2 if data.get("reach") in ("x", 1) else 1
    identifier = f"weapon:{item.id}"
    reach = range_cells if ranged else melee_cells if data.get("mode") == "melee" else None
    options = [manual_option(identifier, item.name, "weapon", character.revision, reach=reach, can_roll=True, bonus=bonus)]
    if not ranged and range_cells and data.get("thrown") in ("x", 1):
        options.append(manual_option(f"{identifier}:thrown", f"{item.name} (geworfen)", "weapon", character.revision,
                                     reach=range_cells, can_roll=True, bonus=bonus))
    if damage is not None and bonus is not None:
        for option in options:
            if option["rangeCells"] is not None:
                option.update(mode="roll", damage=damage)
    return options


def spell_range(value: str | None) -> int | None:
    if not value:
        return None
    if value.strip().lower() in ("touch", "berührung"):
        return 1
    feet = re.fullmatch(r"(?:self \()?([0-9]{1,4})\s*(?:ft\.?|feet|fuß)\)?", value.strip(), re.IGNORECASE)
    return grid_reach(int(feet[1])) if feet else None


def spell_option(character: Character, spell: SpellDefinition, modifiers: dict[str, int]) -> dict:
    data = spell.combat_data or {}
    has_attack = data.get("attack") in ("Melee", "Ranged", "melee", "ranged")
    class_name = rules.class_key(character.class_name).partition(" (")[0]
    ability = modifiers.get(CASTING_ABILITIES.get(class_name, ""))
    proficiency = proficiency_bonus(character.level)
    bonus = proficiency + ability if proficiency is not None and ability is not None else None
    reach = spell_range(spell.range_text)
    option = manual_option(f"spell:{spell.id}", spell.name, "spell", character.revision, reach=reach, can_roll=has_attack)
    if spell.name.strip().casefold() == "fire bolt" and spell.level == 0:
        option.update(canEnterRoll=True, rangeCells=reach or 24)
        if bonus is not None and character.level is not None:
            count = 1 + sum(character.level >= threshold for threshold in (5, 11, 17))
            option.update(mode="roll", attackBonus=bonus, damage=f"{count}d10")
    elif isinstance(effect := data.get("effect"), str) and effect.strip() and not has_attack:
        if DAMAGE_TYPES.isdisjoint(re.findall("[a-z]+", effect.lower())):
            option.update(mode="effect")
    return option

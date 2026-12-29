from sqlalchemy.orm import Session

from . import rules
from .character_options import saving_throw_bonuses
from .combat_options import monster_base_saves
from .errors import VttError, invalid
from .models import Campaign, Character, CharacterStat, Monster
from .play import integer
from .progression import proficiency_bonus
from .spell_rules import scale_damage


def casting_view(level: int, slots: list[dict]) -> dict:
    return {"level": level, "slots": [slot for slot in slots if slot["level"] >= level and slot["maximum"]] if level else []}


def selected_slot(profile: dict, data: dict, *, dm: bool) -> int | None:
    casting = profile.get("casting")
    if casting is None or casting["level"] == 0:
        if "slotLevel" in data:
            raise invalid("Für diesen Angriff wird kein Zauberplatz gewählt.")
        return None

    available = [slot["level"] for slot in casting["slots"] if slot["remaining"]]
    if "slotLevel" not in data and available:
        return available[0]
    level = data.get("slotLevel")
    if "slotLevel" in data and level is None:
        if dm:
            return None
        raise VttError(403, "forbidden", "Eine Freiwirkung kann die Spielleitung erfassen.")
    if type(level) is not int or level not in available:
        raise invalid("Wähle einen verfügbaren Zauberplatz ab dem Grad des Zaubers.")
    return level


def with_slot_damage(profile: dict, slot_level: int | None) -> dict:
    if slot_level is None or not profile.get("extraDicePerSlot"):
        return profile
    extra_levels = slot_level - profile["casting"]["level"]
    return {**profile, "damage": scale_damage(profile["damage"], extra_levels * profile["extraDicePerSlot"])}


def target_save_bonus(db: Session, character: Character | None, monster: Monster | None, ability: str) -> int | None:
    if character is not None:
        override = db.get(CharacterStat, (character.id, "save", ability))
        if override is not None:
            return override.value
        stat = db.get(CharacterStat, (character.id, "ability", ability))
        if stat is None:
            return None
        ruleset = db.get(Campaign, character.campaign_id).ruleset_code
        return saving_throw_bonuses(ruleset, character.class_name, {ability: rules.ability_modifier(stat.value)},
                                    proficiency_bonus(character.level))[ability]
    if monster is not None:
        return {**monster_base_saves(monster), **monster.save_overrides}.get(ability)
    return None


def resolve_save(db: Session, profile: dict, character: Character | None, monster: Monster | None, data: dict,
                 *, dm: bool) -> dict:
    if "manualDamage" in data or "manualRoll" in data:
        raise invalid("Werte für diese Aktion den Rettungswurf aus.")
    spec = profile["savingThrow"]
    if "saveBonus" in data:
        if not dm:
            raise VttError(403, "forbidden", "Die Spielleitung kann den Rettungswurfbonus eintragen.")
        bonus = integer(data["saveBonus"], -99, 99, "Rettungswurfbonus")
    else:
        bonus = target_save_bonus(db, character, monster, spec["ability"])
    if bonus is None:
        raise invalid("Für das Ziel fehlt der Rettungswurfbonus. Die Spielleitung kann ihn eintragen.")
    bonus_damage = integer(data.get("bonusDamage", 0), 0, 9999, "Zusatzschaden")
    die = rules.roll_die(20)
    total = die + bonus
    success = total >= spec["dc"]
    damage = None
    if not success or spec["halfOnSuccess"]:
        damage = rules.roll_damage(profile["damage"])
        if bonus_damage:
            damage["bonus"] = bonus_damage
        damage["total"] = max(0, damage["total"] + bonus_damage)
        if success:
            damage["beforeSave"] = damage["total"]
            damage["total"] //= 2
    return {"outcome": "saved" if success else "failed_save", "hitRoll": None, "damage": damage,
            "savingThrow": {**spec, "roll": {"die": die, "bonus": bonus, "total": total}}}

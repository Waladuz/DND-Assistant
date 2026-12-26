from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import rules
from .campaigns import require_membership
from .character_state import slot_limits
from .characters import accessible_character
from .errors import VttError, invalid
from .identity import now
from .inventory import decide_item, inventory_action, request_item
from .models import Character, CharacterEvent, CharacterStat, Role, SlotOverride, User

FIELDS = {
    "temp_hp": {"value"}, "damage": {"quantity"}, "condition": {"condition", "enabled"},
    "short_rest": {"dice"}, "long_rest": set(), "roll": {"expression"},
    "spend_slot": {"level"}, "restore_slot": {"level"}, "slot_override": {"limits"},
    "equip": {"stackId", "quantity"}, "unequip": {"stackId", "quantity"},
    "consume": {"stackId", "quantity"}, "remove_item": {"stackId", "quantity"}, "request_item": {"itemId", "quantity"},
}


def integer(value, minimum: int, maximum: int, label: str) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise invalid(f"{label} muss eine Ganzzahl zwischen {minimum} und {maximum} sein.")
    return value


def uuid_value(value) -> UUID:
    try:
        if isinstance(value, str) and len(value) == 36:
            return UUID(value)
    except ValueError:
        pass
    raise invalid("Die ID muss eine UUID sein.")


def boolean(value) -> bool:
    if type(value) is not bool:
        raise invalid("Für diese Aktion ist ein Wahrheitswert nötig.")
    return value


def record(db, character, actor, action, operation_id, inputs, result):
    character.revision += 1
    db.add(CharacterEvent(
        character_id=character.id, campaign_id=character.campaign_id, revision=character.revision,
        actor_id=actor.id, operation_id=operation_id, action=action, inputs=inputs, result=result,
    ))


def apply_action(db: Session, campaign_id: UUID, character_id: UUID, actor: User,
                 action, payload, expected: int, operation_id: UUID) -> dict:
    if not isinstance(action, str) or action not in FIELDS or not isinstance(payload, dict) or set(payload) != FIELDS[action]:
        raise invalid("Unbekannte Aktion oder ungültige Eingabefelder.")
    character, role = accessible_character(db, campaign_id, character_id, actor, write=True)
    if action == "slot_override" and role != Role.DM:
        raise VttError(403, "forbidden", "Nur die Spielleitung kann Platzlimits überschreiben.")
    inputs = {"revision": expected, "payload": payload}
    previous = db.scalar(select(CharacterEvent).where(
        CharacterEvent.character_id == character_id, CharacterEvent.actor_id == actor.id,
        CharacterEvent.operation_id == operation_id,
    ))
    if previous:
        if previous.action != action or previous.inputs != inputs:
            raise VttError(409, "operation_conflict", "Diese Anfrage wurde mit anderen Werten bereits verarbeitet.")
        return {"revision": character.revision, **previous.result}
    if character.revision != expected:
        raise VttError(409, "revision_conflict", "Der Charakter wurde inzwischen geändert. Prüfe den aktuellen Stand.")
    result = execute(db, character, actor, action, payload)
    record(db, character, actor, action, operation_id, inputs, result)
    return {"revision": character.revision, **result}


def execute(db: Session, char: Character, actor: User, action: str, data: dict) -> dict:
    match action:
        case "equip" | "unequip" | "consume" | "remove_item":
            return inventory_action(db, char, action, uuid_value(data["stackId"]),
                                    integer(data["quantity"], 1, 999, "Menge"))
        case "request_item":
            return request_item(db, char, uuid_value(data["itemId"]), actor.id,
                                integer(data["quantity"], 1, 999, "Menge"))
        case "temp_hp":
            previous = char.temp_hp
            char.temp_hp = integer(data["value"], 0, 9999, "Temporäre TP")
            return {"summary": f"Temporäre TP: {previous} → {char.temp_hp}", "previous": previous, "current": char.temp_hp}
        case "damage":
            requested = integer(data["quantity"], 1, 9999, "Schaden")
            before, previous_temp = char.hp_current, char.temp_hp
            absorbed = min(requested, char.temp_hp)
            char.temp_hp -= absorbed
            char.hp_current = max(0, char.hp_current - (requested - absorbed))
            return {"summary": f"{requested} Schaden · TP {before} → {char.hp_current} · temporäre TP {previous_temp} → {char.temp_hp}",
                    "previous": before, "current": char.hp_current, "absorbed": absorbed}
        case "condition":
            return set_condition(char, data)
        case "short_rest" | "long_rest":
            return rest(db, char, action, data)
        case "spend_slot" | "restore_slot":
            return change_slot(db, char, action, integer(data["level"], 1, 9, "Zaubergrad"))
        case "slot_override":
            return change_override(db, char, data["limits"])
        case "roll":
            expression = data["expression"]
            if not isinstance(expression, str) or len(expression) > 16:
                raise invalid("Gib einen Würfelwurf wie 1d20+3 ein.")
            try:
                result = rules.roll_expression(expression.strip())
            except ValueError:
                raise invalid("Gib einen Wurf wie 1d20+3 mit höchstens 20 Würfeln ein.") from None
            shown = ", ".join(str(roll) for roll in result["rolls"])
            return {**result, "summary": f"{result['expression']} → {result['total']} ({shown})"}
    raise ValueError(f"Unmapped action: {action}")


def set_condition(char: Character, data: dict) -> dict:
    condition, enabled = data["condition"], boolean(data["enabled"])
    if not isinstance(condition, str) or condition not in rules.CONDITIONS:
        raise invalid("Dieser Zustand ist unbekannt.")
    conditions = set(char.conditions)
    if (condition in conditions) == enabled:
        raise invalid("Der Zustand wurde bereits geändert.")
    if enabled:
        conditions.add(condition)
    else:
        conditions.remove(condition)
    char.conditions = sorted(conditions)
    return {"summary": "Zustand hinzugefügt" if enabled else "Zustand entfernt", "condition": condition}


def change_slot(db: Session, char: Character, action: str, level: int) -> dict:
    index = level - 1
    maximum = slot_limits(db, char)[index]
    spent = char.spent_slots.copy()
    if action == "spend_slot":
        if spent[index] >= maximum:
            raise invalid("Für diesen Grad ist kein Zauberplatz verfügbar.")
        spent[index] += 1
    else:
        if spent[index] <= 0 or maximum == 0:
            raise invalid("Für diesen Grad ist kein verbrauchter Platz zu korrigieren.")
        spent[index] -= 1
    char.spent_slots = spent
    remaining = max(0, maximum - spent[index])
    return {"summary": f"Zauberplätze Grad {level}: {remaining}/{maximum} verfügbar", "level": level, "remaining": remaining}


def change_override(db: Session, char: Character, values) -> dict:
    old_limits = slot_limits(db, char)
    override = db.get(SlotOverride, char.id)
    if values is None:
        if not override:
            raise invalid("Es ist kein manuelles Platzlimit gesetzt.")
        db.delete(override)
        return {"summary": "Manuelle Platzlimits entfernt", "previous": old_limits,
                "current": rules.default_slots(char.class_name, char.level)}
    if not isinstance(values, list) or len(values) != 9:
        raise invalid("Für die Zaubergrade 1–9 werden neun Limits benötigt.")
    limits = [integer(value, 0, 2_147_483_647, "Platzlimit") for value in values]
    if override is None:
        db.add(SlotOverride(character_id=char.id, limits=limits))
    else:
        override.limits = limits
    return {"summary": "Manuelle Platzlimits gespeichert", "previous": old_limits, "current": limits}


def rest(db: Session, char: Character, action: str, data: dict) -> dict:
    previous_hp = char.hp_current
    if action == "long_rest":
        if previous_hp == 0:
            raise invalid("Für eine lange Rast hat der Charakter zu Beginn mindestens 1 TP.")
        recovered = min(char.hit_dice_spent, max(1, (char.level or 0) // 2))
        char.hp_current = char.hp_max
        char.temp_hp = 0
        char.hit_dice_spent -= recovered
        char.spent_slots = [0] * 9
        return {"summary": f"Lange Rast · TP {previous_hp} → {char.hp_current} · {recovered} Trefferwürfel zurück",
                "previous": previous_hp, "current": char.hp_current, "recoveredDice": recovered}
    count = integer(data["dice"], 0, (char.level or 0) - char.hit_dice_spent, "Trefferwürfel")
    rolls = []
    modifier = 0
    if count:
        sides = rules.HIT_DICE.get(rules.class_key(char.class_name))
        constitution = db.get(CharacterStat, (char.id, "ability", "constitution"))
        if not sides or constitution is None:
            raise invalid("Für Trefferwürfel braucht der Charakter eine bekannte Klasse und einen Konstitutionswert.")
        rolls = [rules.roll_die(sides) for _ in range(count)]
        modifier = rules.ability_modifier(constitution.value)
        char.hp_current = min(char.hp_max, previous_hp + sum(max(0, roll + modifier) for roll in rolls))
        char.hit_dice_spent += count
    return {"summary": f"Kurze Rast · TP {previous_hp} → {char.hp_current} · {count} Trefferwürfel eingesetzt",
            "previous": previous_hp, "current": char.hp_current, "rolls": rolls, "modifier": modifier}


def handle_decision(db: Session, campaign_id: UUID, character_id: UUID, request_id: UUID, actor: User, approved: bool):
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    character, _ = accessible_character(db, campaign_id, character_id, actor, write=True)
    result = decide_item(db, character, request_id, actor.id, approved, now())
    if result:
        record(db, character, actor, "item_decision", uuid4(), {"requestId": str(request_id)}, result)

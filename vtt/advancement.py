from sqlalchemy import select
from sqlalchemy.orm import Session

from .errors import VttError, invalid
from .features_2024 import ability_improvement_available, features_view, progression_values
from .models import Campaign, Character, CharacterEvent, CharacterStat, SlotOverride
from .progression import LevelState, level_up_requirements, plan_level_up, proficiency_bonus, subclass_options
from .rulebooks import RULEBOOKS, Rulebook


def level_state(character: Character, constitution: int | None) -> LevelState:
    return LevelState(character.level, character.class_name, constitution, character.hp_max, character.subclass_code)


def latest_level_up(db: Session, character: Character) -> CharacterEvent | None:
    event = db.get(CharacterEvent, (character.id, character.revision))
    return event if event and event.action == "level_up" else None


def learned_features(book: Rulebook, class_name: str | None, subclass_code: str | None, level: int | None) -> list[dict]:
    if not book.advancement_2024 or level is None:
        return []
    option = book.selected_subclass(class_name, subclass_code)
    chosen = option.code if option and level >= option.unlock_level else None
    return features_view(book.class_code(class_name), chosen, level)


def form_view(db: Session, character: Character, book: Rulebook, constitution: int | None, *, can_apply: bool) -> dict:
    undo = latest_level_up(db, character) if can_apply else None
    undo_level = undo.result["before"]["level"] if undo else None
    state = level_state(character, constitution)
    try:
        level, die, _ = level_up_requirements(state)
    except ValueError as error:
        return {"reason": str(error), "nextLevel": None, "hitDie": None, "subclassOptions": [], "subclassOption": None,
                "abilityImprovement": False, "undoLevel": undo_level, "canApply": can_apply}
    options = [
        {**option.view(), "features": [
            feature for feature in learned_features(book, state.class_name, option.code, level)
            if feature["source"] == "subclass"
        ]}
        for option in subclass_options(state, book, level)
    ]
    return {"reason": None, "nextLevel": level, "hitDie": die, "subclassOptions": options,
            "subclassOption": options[0] if options else None,
            "abilityImprovement": book.advancement_2024 and ability_improvement_available(book.class_code(state.class_name), level),
            "undoLevel": undo_level, "canApply": can_apply}


def preview(db: Session, character: Character, payload: dict) -> dict:
    campaign = db.get(Campaign, character.campaign_id)
    book = RULEBOOKS[campaign.ruleset_code]
    scores = dict(db.execute(select(CharacterStat.code, CharacterStat.value).where(
        CharacterStat.character_id == character.id, CharacterStat.kind == "ability",
    )).all())
    state = level_state(character, scores.get("constitution"))
    try:
        change = plan_level_up(state, book, payload["roll"], payload["subclassCode"],
                              ability_increases=payload.get("abilityIncreases"), scores=scores)
    except ValueError as error:
        raise invalid(str(error)) from None

    override = db.get(SlotOverride, character.id)
    before_features = {feature["id"] for feature in learned_features(book, state.class_name, state.subclass_code, state.level)}
    after_features = learned_features(book, state.class_name, change.subclass_code, change.level)
    class_code = book.class_code(state.class_name)
    before_values = progression_values(class_code, state.level) if book.advancement_2024 else {}
    after_values = progression_values(class_code, change.level) if book.advancement_2024 else {}
    return {
        "expectedRevision": character.revision, "ruleset": campaign.ruleset_code,
        "baseHp": change.base_hp, "constitutionModifier": change.constitution_modifier, "hpGain": change.hp_gain,
        "retroactiveHp": change.retroactive_hp,
        "abilityChanges": [{"code": value.code, "before": value.before, "after": value.after} for value in change.ability_changes],
        "newFeatures": [feature for feature in after_features if feature["id"] not in before_features],
        "progressionChanges": [{"name": name, "before": before_values.get(name), "after": value}
                               for name, value in after_values.items() if value != before_values.get(name)],
        "slotsOverridden": override is not None,
        "before": {"level": state.level, "hpMax": state.hp_max, "subclassCode": state.subclass_code,
                   "proficiency": proficiency_bonus(state.level), "hpCurrent": character.hp_current,
                   "slots": override.limits if override else book.spell_slots(state.class_name, state.level)},
        "after": {"level": change.level, "hpMax": change.hp_max, "subclassCode": change.subclass_code,
                  "proficiency": proficiency_bonus(change.level), "hpCurrent": character.hp_current,
                  "slots": override.limits if override else book.spell_slots(state.class_name, change.level)},
    }


def level_up(db: Session, character: Character, payload: dict) -> dict:
    result = preview(db, character, payload)
    after = result["after"]
    character.level = after["level"]
    character.hp_max = after["hpMax"]
    character.subclass_code = after["subclassCode"]
    for ability in result["abilityChanges"]:
        db.get(CharacterStat, (character.id, "ability", ability["code"])).value = ability["after"]
    summary = f"Stufenaufstieg auf Stufe {character.level} · +{result['hpGain']} maximale TP"
    if result["abilityChanges"]:
        summary += " · Attributsverbesserung"
    return {**result, "summary": summary}


def undo_level_up(db: Session, character: Character) -> dict:
    event = latest_level_up(db, character)
    if event is None:
        raise VttError(409, "level_up_undo_conflict", "Der Stufenaufstieg muss die letzte Änderung am Charakter sein.")
    before = event.result["before"]
    previous_level = character.level
    character.level = before["level"]
    character.hp_max = before["hpMax"]
    character.subclass_code = before["subclassCode"]
    abilities = event.result.get("abilityChanges", [])
    for ability in abilities:
        db.get(CharacterStat, (character.id, "ability", ability["code"])).value = ability["before"]
    return {"revertedRevision": event.revision, "ruleset": event.result["ruleset"],
            "before": event.result["after"], "after": before,
            "abilityChanges": [{"code": ability["code"], "before": ability["after"], "after": ability["before"]}
                               for ability in abilities],
            "summary": f"Stufenaufstieg zurückgenommen · Stufe {previous_level} → {character.level}"}

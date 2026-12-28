from collections.abc import Mapping
from dataclasses import dataclass

from .features_2024 import ability_improvement_available
from .rulebooks import Rulebook, Subclass, resolve_subclass
from .rules import ABILITIES, HIT_DICE, ability_modifier, class_key


@dataclass(frozen=True)
class LevelState:
    level: int | None
    class_name: str | None
    constitution: int | None
    hp_max: int
    subclass_code: str | None


@dataclass(frozen=True)
class AbilityChange:
    code: str
    before: int
    after: int


@dataclass(frozen=True)
class LevelUp:
    level: int
    base_hp: int
    constitution_modifier: int
    hp_gain: int
    hp_max: int
    subclass_code: str | None
    ability_changes: tuple[AbilityChange, ...]
    retroactive_hp: int


def proficiency_bonus(level: int | None) -> int | None:
    return 2 + (level - 1) // 4 if level is not None and 1 <= level <= 20 else None


def level_up_requirements(state: LevelState) -> tuple[int, int, int]:
    if state.level is None or not 1 <= state.level < 20:
        raise ValueError("Der Stufenaufstieg steht von Stufe 1 bis 19 zur Verfügung.")
    die = HIT_DICE.get(class_key(state.class_name))
    if die is None:
        raise ValueError("Für diese Klasse fehlt die Zuordnung eines Trefferwürfels.")
    if state.constitution is None:
        raise ValueError("Für den Stufenaufstieg fehlt der Konstitutionswert.")
    return state.level + 1, die, ability_modifier(state.constitution)


def subclass_options(state: LevelState, book: Rulebook, level: int) -> tuple[Subclass, ...]:
    if book.selected_subclass(state.class_name, state.subclass_code):
        return ()
    if not book.advancement_2024 and (state.subclass_code is not None or book.class_code(state.class_name) != class_key(state.class_name)):
        return ()
    return tuple(option for option in book.subclasses_for(state.class_name) if level >= option.unlock_level)


def plan_ability_increase(state: LevelState, book: Rulebook, level: int, increases,
                          scores: Mapping[str, int]) -> tuple[AbilityChange, ...]:
    if increases is None or increases == {}:
        return ()
    if not book.advancement_2024 or not ability_improvement_available(book.class_code(state.class_name), level):
        raise ValueError("Diese Stufe bietet keine Attributsverbesserung an.")
    if (not isinstance(increases, dict) or increases.keys() - set(ABILITIES)
            or any(type(value) is not int or value not in (1, 2) for value in increases.values())
            or sum(increases.values()) != 2):
        raise ValueError("Erhöhe ein Attribut um 2 oder zwei unterschiedliche Attribute um je 1.")
    changes = []
    for code in ABILITIES:
        if code not in increases:
            continue
        before = scores.get(code)
        if before is None or before < 1 or before + increases[code] > 20:
            raise ValueError("Für die Attributsverbesserung brauchst du einen hinterlegten Wert und darfst 20 nicht überschreiten.")
        changes.append(AbilityChange(code, before, before + increases[code]))
    return tuple(changes)


def plan_level_up(state: LevelState, book: Rulebook, roll: int | None, subclass_code: str | None, *,
                  ability_increases=None, scores: Mapping[str, int] | None = None) -> LevelUp:
    level, die, modifier = level_up_requirements(state)
    if roll is not None and (type(roll) is not int or not 1 <= roll <= die):
        raise ValueError(f"Gib ein Würfelergebnis zwischen 1 und {die} ein.")
    subclass = state.subclass_code
    selected = book.selected_subclass(state.class_name, subclass)
    if selected or (subclass is not None and not book.advancement_2024):
        if subclass_code not in (None, selected.code if selected else subclass):
            raise ValueError("Die bereits gewählte Subklasse bleibt beim Stufenaufstieg bestehen.")
    elif subclass_code is not None or subclass_options(state, book, level):
        option = resolve_subclass(book, book.class_code(state.class_name), level, subclass_code)
        subclass = option.code if option else None
    changes = plan_ability_increase(state, book, level, ability_increases, scores or {})
    constitution = next((change for change in changes if change.code == "constitution"), None)
    next_modifier = ability_modifier(constitution.after) if constitution else modifier
    retroactive = (level - 1) * (next_modifier - modifier)
    base = die // 2 + 1 if roll is None else roll
    gain = max(1, base + next_modifier) + retroactive
    if state.hp_max + gain > 2_147_483_647:
        raise ValueError("Das Trefferpunkte-Maximum ist für diesen Aufstieg zu hoch.")
    return LevelUp(level, base, next_modifier, gain, state.hp_max + gain, subclass, changes, retroactive)

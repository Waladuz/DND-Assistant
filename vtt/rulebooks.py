from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .features_2024 import ADDITIONAL_SUBCLASSES
from .rules import class_key, default_slots

LEGACY = "legacy"
SRD_2014 = "srd-5.1"
SRD_2024 = "srd-5.2.1"

CLASS_LABELS = MappingProxyType({
    "artificer": "Artificer", "barbarian": "Barbar", "bard": "Barde", "cleric": "Kleriker", "druid": "Druide", "fighter": "Kämpfer",
    "monk": "Mönch", "paladin": "Paladin", "ranger": "Waldläufer", "rogue": "Schurke",
    "sorcerer": "Zauberer", "warlock": "Hexenmeister", "wizard": "Magier",
})


@dataclass(frozen=True)
class Subclass:
    code: str
    name: str
    unlock_level: int

    def view(self) -> dict:
        return {"code": self.code, "name": self.name, "unlockLevel": self.unlock_level}


@dataclass(frozen=True)
class Rulebook:
    label: str
    subclasses: Mapping[str, tuple[Subclass, ...]]
    first_level_half_slots: bool = False
    full_hit_dice_recovery: bool = False
    short_rest_minimum_hp: int = 0
    minimum_hit_die_healing: int = 0
    advancement_2024: bool = False

    def class_code(self, class_name: str | None) -> str:
        code = class_key(class_name)
        return "wizard" if self.subclasses and code == "wizard (bladesinger)" else code

    def spell_slots(self, class_name: str | None, level: int | None) -> list[int]:
        return default_slots(self.class_code(class_name), level, first_level_half_slots=self.first_level_half_slots)

    def recovered_hit_dice(self, level: int | None, spent: int) -> int:
        return spent if self.full_hit_dice_recovery else min(spent, max(1, (level or 0) // 2))

    def subclasses_for(self, class_name: str | None) -> tuple[Subclass, ...]:
        return self.subclasses.get(self.class_code(class_name), ())

    def selected_subclass(self, class_name: str | None, code: str | None) -> Subclass | None:
        if code is None and self.advancement_2024 and class_key(class_name) == "wizard (bladesinger)":
            code = "bladesinger"
        return next((option for option in self.subclasses_for(class_name) if option.code == code), None)


SUBCLASS_DATA = (
    ("barbarian", "berserker", "Path of the Berserker", 3, "Path of the Berserker"),
    ("bard", "lore", "College of Lore", 3, "College of Lore"),
    ("cleric", "life", "Life Domain", 1, "Life Domain"),
    ("druid", "land", "Circle of the Land", 2, "Circle of the Land"),
    ("fighter", "champion", "Champion", 3, "Champion"),
    ("monk", "open-hand", "Way of the Open Hand", 3, "Warrior of the Open Hand"),
    ("paladin", "devotion", "Oath of Devotion", 3, "Oath of Devotion"),
    ("ranger", "hunter", "Hunter", 3, "Hunter"),
    ("rogue", "thief", "Thief", 3, "Thief"),
    ("sorcerer", "draconic", "Draconic Bloodline", 1, "Draconic Sorcery"),
    ("warlock", "fiend", "The Fiend", 1, "Fiend Patron"),
    ("wizard", "evocation", "School of Evocation", 2, "Evoker"),
)

RULEBOOKS = MappingProxyType({
    LEGACY: Rulebook("Legacy", MappingProxyType({})),
    SRD_2014: Rulebook("D&D 5e (2014) · SRD 5.1", MappingProxyType({
        class_code: (Subclass(code, name, level),) for class_code, code, name, level, _ in SUBCLASS_DATA
    })),
    SRD_2024: Rulebook("D&D 5e (2024) · SRD 5.2.1", MappingProxyType({
        class_code: (Subclass(code, name, 3), *(Subclass(key, title, 3) for key, title in ADDITIONAL_SUBCLASSES.get(class_code, ())))
        for class_code, code, _, _, name in SUBCLASS_DATA
    }), first_level_half_slots=True, full_hit_dice_recovery=True, short_rest_minimum_hp=1, minimum_hit_die_healing=1,
                      advancement_2024=True),
})


def resolve_subclass(book: Rulebook, class_code: str, level: int, selected: str | None,
                     *, required: bool = True) -> Subclass | None:
    options = tuple(option for option in book.subclasses_for(class_code) if level >= option.unlock_level)
    if selected is not None:
        option = next((option for option in options if option.code == selected), None)
        if option is None:
            raise ValueError("Diese Subklasse ist für Klasse, Regelversion und Stufe nicht verfügbar.")
        return option
    if required and options:
        raise ValueError("Wähle eine freigeschaltete Subklasse.")
    return None

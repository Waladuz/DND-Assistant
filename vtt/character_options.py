from dataclasses import dataclass

from .errors import invalid
from .identity import validated_label
from .rulebooks import CLASS_LABELS, RULEBOOKS, SRD_2014, resolve_subclass
from .rules import ABILITIES, SKILL_ABILITIES, class_key


@dataclass(frozen=True)
class Training:
    limit: int
    saves: tuple[str, str]
    skills: tuple[str, ...]


CLASS_TRAINING = {
    "artificer": Training(2, ("constitution", "intelligence"),
                           ("arcana", "history", "investigation", "medicine", "nature", "perception", "sleight_of_hand")),
    "barbarian": Training(2, ("strength", "constitution"),
                           ("animal_handling", "athletics", "intimidation", "nature", "perception", "survival")),
    "bard": Training(3, ("dexterity", "charisma"), tuple(SKILL_ABILITIES)),
    "cleric": Training(2, ("wisdom", "charisma"), ("history", "insight", "medicine", "persuasion", "religion")),
    "druid": Training(2, ("intelligence", "wisdom"),
                       ("arcana", "animal_handling", "insight", "medicine", "nature", "perception", "religion", "survival")),
    "fighter": Training(2, ("strength", "constitution"), (
        "acrobatics", "animal_handling", "athletics", "history", "insight", "intimidation", "perception", "persuasion", "survival",
    )),
    "monk": Training(2, ("strength", "dexterity"), ("acrobatics", "athletics", "history", "insight", "religion", "stealth")),
    "paladin": Training(2, ("wisdom", "charisma"), ("athletics", "insight", "intimidation", "medicine", "persuasion", "religion")),
    "ranger": Training(3, ("strength", "dexterity"),
                        ("animal_handling", "athletics", "insight", "investigation", "nature", "perception", "stealth", "survival")),
    "rogue": Training(4, ("dexterity", "intelligence"), (
        "acrobatics", "athletics", "deception", "insight", "intimidation", "investigation", "perception", "persuasion",
        "sleight_of_hand", "stealth",
    )),
    "sorcerer": Training(2, ("constitution", "charisma"), ("arcana", "deception", "insight", "intimidation", "persuasion", "religion")),
    "warlock": Training(2, ("wisdom", "charisma"), ("arcana", "deception", "history", "intimidation", "investigation", "nature", "religion")),
    "wizard": Training(2, ("intelligence", "wisdom"), ("arcana", "history", "insight", "investigation", "medicine", "nature", "religion")),
}
SKILL_ADDITIONS_2024 = {"fighter": "persuasion", "wizard": "nature"}
SPECIES_COMMON = ("Drachenblütiger", "Elf", "Gnom", "Halbling", "Mensch", "Tiefling", "Zwerg")
SPECIES_2014 = (*SPECIES_COMMON, "Halbelf", "Halbork")
SPECIES_2024 = (*SPECIES_COMMON, "Aasimar", "Goliath", "Ork")
SPECIES_SUPPLEMENTS = (
    "Aarakocra", "Astralelf", "Autognom", "Changeling", "Duergar", "Eladrin", "Fee", "Firbolg",
    "Genasi", "Giff", "Githyanki", "Githzerai", "Goblin", "Grottenschrat", "Hadozee", "Harengon", "Hobgoblin",
    "Kalashtar", "Kender", "Kenku", "Khoravar", "Kobold", "Leonin", "Locathah", "Loxodon", "Meereself",
    "Minotaur", "Owlin", "Plasmoid", "Satyr", "Shadar-kai", "Shifter", "Simic-Hybrid", "Tabaxi", "Thri-Kreen",
    "Tiefengnom", "Tortle", "Triton", "Verdan", "Warforged", "Yuan-ti", "Zentaur",
)


def training_for(ruleset: str, class_name: str | None) -> Training | None:
    code = class_key(class_name).partition(" (")[0]
    training = CLASS_TRAINING.get(code)
    if training and ruleset == SRD_2014 and code in SKILL_ADDITIONS_2024:
        added = SKILL_ADDITIONS_2024[code]
        return Training(training.limit, training.saves, tuple(skill for skill in training.skills if skill != added))
    return training


def saving_throw_bonuses(ruleset: str, class_name: str | None, modifiers: dict[str, int], proficiency: int | None) -> dict[str, int]:
    training = training_for(ruleset, class_name)
    return {
        ability: modifiers[ability] + ((proficiency or 0) if training and ability in training.saves else 0)
        for ability in ABILITIES if ability in modifiers
    }


def options_view(ruleset: str) -> dict:
    book = RULEBOOKS[ruleset]
    core = SPECIES_2014 if ruleset == SRD_2014 else SPECIES_2024
    earlier = SPECIES_2024 if ruleset == SRD_2014 else SPECIES_2014
    options = []
    for code, name in sorted(CLASS_LABELS.items(), key=lambda entry: entry[1]):
        training = training_for(ruleset, code)
        subclasses = [option.view() for option in book.subclasses_for(code)]
        options.append({"code": code, "name": name, "subclasses": subclasses,
                        "subclass": subclasses[0] if subclasses else None,
                        "skills": list(training.skills), "skillLimit": training.limit})
    return {"classOptions": options, "coreSpecies": sorted(core),
            "additionalSpecies": sorted((set(earlier) | set(SPECIES_SUPPLEMENTS)) - set(core)),
            "customClassForPlayer": not book.subclasses}


def optional_name(value, label: str) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return validated_label(value, label, 100)


def class_selection(ruleset: str, kind: str, level: int | None, name, subclass_code) -> tuple[str | None, str | None]:
    name = optional_name(name, "Die Klasse")
    book = RULEBOOKS[ruleset]
    code = class_key(name)
    if book.subclasses and kind == "pc" and code not in CLASS_LABELS:
        raise invalid("Wähle eine Klasse aus dem Regelpaket der Kampagne.")
    try:
        subclass = resolve_subclass(book, code, level or 0, subclass_code, required=kind == "pc")
    except ValueError as error:
        raise invalid(str(error)) from None
    return CLASS_LABELS.get(code, name), subclass.code if subclass else None


def class_skills(ruleset: str, class_name: str | None, values) -> list[str]:
    training = training_for(ruleset, class_name)
    allowed = training.skills if training else ()
    if not isinstance(values, list) or len(values) > (training.limit if training else 0):
        raise invalid("Die Anzahl der gewählten Klassenfertigkeiten passt nicht zur Klasse.")
    if any(not isinstance(value, str) or value not in allowed for value in values) or len(set(values)) != len(values):
        raise invalid("Wähle unterschiedliche Fertigkeiten aus der Klassenliste.")
    return sorted(values)

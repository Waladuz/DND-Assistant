from dataclasses import dataclass

from . import rules
from .errors import invalid
from .rulebooks import SRD_2024


@dataclass(frozen=True)
class SpellRule:
    damage: str
    range_cells: int
    save_ability: str | None = None
    half_on_success: bool = False
    scale_cantrip: bool = False
    extra_dice_per_slot: int = 0
    table_note: str | None = None

    def view(self) -> dict:
        result = {
            "resolution": "save" if self.save_ability else "attack",
            "damage": self.damage, "rangeCells": self.range_cells, "scaleCantrip": self.scale_cantrip,
            "extraDicePerSlot": self.extra_dice_per_slot,
        }
        if self.save_ability:
            result.update(saveAbility=self.save_ability, halfOnSuccess=self.half_on_success)
        return result


COMPATIBLE_RULES = {
    ("fire bolt", 0): SpellRule("1d10", 24, scale_cantrip=True),
    ("guiding bolt", 1): SpellRule("4d6", 24, extra_dice_per_slot=1,
                                 table_note="Vorteil für den nächsten Angriff auf das Ziel am Spieltisch auswerten."),
    ("sacred flame", 0): SpellRule("1d8", 12, "dexterity", scale_cantrip=True),
    ("hellish rebuke", 1): SpellRule("2d10", 12, "dexterity", half_on_success=True, extra_dice_per_slot=1,
                                    table_note="Auslöser und Verfügbarkeit der Reaktion am Spieltisch prüfen."),
}

# Numeric combat rules from SRD 5.2.1. See docs/RULES.md for attribution.
SRD_2024_RULES = {
    **COMPATIBLE_RULES,
    ("chill touch", 0): SpellRule("1d10", 1, scale_cantrip=True,
                                 table_note="Bei einem Treffer die vorübergehende Heilsperre am Spieltisch führen."),
    ("inflict wounds", 1): SpellRule("2d10", 1, "constitution", half_on_success=True, extra_dice_per_slot=1),
    ("poison spray", 0): SpellRule("1d12", 6, scale_cantrip=True),
    ("ray of frost", 0): SpellRule("1d8", 12, scale_cantrip=True,
                                  table_note="Bei einem Treffer die verringerte Bewegungsrate am Spieltisch führen."),
    ("ray of sickness", 1): SpellRule("2d8", 12, extra_dice_per_slot=1,
                                     table_note="Bei einem Treffer den Zustand Vergiftet am Spieltisch führen."),
    ("shocking grasp", 0): SpellRule("1d8", 1, scale_cantrip=True,
                                    table_note="Bei einem Treffer den Ausfall von Gelegenheitsangriffen am Spieltisch führen."),
    ("vicious mockery", 0): SpellRule("1d6", 12, "wisdom", scale_cantrip=True,
                                     table_note="Bei misslungenem Rettungswurf den Nachteil auf den nächsten Angriff am Spieltisch führen."),
}


def default_rule(name: str, level: int, ruleset: str) -> SpellRule | None:
    source = SRD_2024_RULES if ruleset == SRD_2024 else COMPATIBLE_RULES
    return source.get((name.strip().casefold(), level))


def validate_override(value, level: int) -> dict | None:
    if value is None or value == {"resolution": "manual"}:
        return value
    if not isinstance(value, dict) or value.get("resolution") not in ("attack", "save"):
        raise invalid("Wähle Paketregel, manuelle Auswertung, Trefferwurf oder Rettungswurf.")
    is_save = value["resolution"] == "save"
    required = {"resolution", "damage", "rangeCells"} | ({"saveAbility"} if is_save else set())
    allowed = required | {"scaleCantrip", "extraDicePerSlot"} | ({"halfOnSuccess"} if is_save else set())
    if not required <= value.keys() <= allowed:
        raise invalid("Die Felder der Kampfregel passen nicht zur gewählten Auswertung.")
    ability = value.get("saveAbility")
    reach = value["rangeCells"]
    half = value.get("halfOnSuccess", False)
    cantrip = value.get("scaleCantrip", False)
    extra = value.get("extraDicePerSlot", 0)
    if is_save and ability not in rules.ABILITIES:
        raise invalid("Wähle das Attribut für den Rettungswurf.")
    if type(reach) is not int or not 1 <= reach <= 1024:
        raise invalid("Gib eine Reichweite von 1 bis 1024 Rasterfeldern ein.")
    if type(half) is not bool or type(cantrip) is not bool or type(extra) is not int or not 0 <= extra <= 20:
        raise invalid("Die Angaben für Halbierung oder Schadenssteigerung sind ungültig.")
    if (cantrip and level != 0) or (extra and level == 0):
        raise invalid("Wähle eine Schadenssteigerung, die zum Grad des Zaubers passt.")
    try:
        damage = rules.damage_expression(value["damage"])
        if cantrip or extra:
            count, _, _ = rules.dice_terms(damage)
            if count + (3 if cantrip else (9 - level) * extra) > 20:
                raise ValueError("Too many damage dice")
    except ValueError:
        raise invalid("Gib gültigen Schaden ein. Eine Steigerung benötigt eine Würfelformel mit höchstens 20 Würfeln auf der höchsten Stufe.") from None
    return SpellRule(damage, reach, ability, half, cantrip, extra).view()


def spell_rule(configured: dict | None, preset: SpellRule | None) -> SpellRule | None:
    if configured is None:
        return preset
    if configured["resolution"] == "manual":
        return None
    return SpellRule(
        configured["damage"], configured["rangeCells"], configured.get("saveAbility"),
        configured.get("halfOnSuccess", False), configured["scaleCantrip"], configured["extraDicePerSlot"],
    )


def scale_damage(expression: str, extra_dice: int) -> str:
    if not extra_dice:
        return expression
    count, sides, modifier = rules.dice_terms(expression)
    return f"{count + extra_dice}d{sides}" + (f"{modifier:+}" if modifier else "")

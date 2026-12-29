from sqlalchemy import select
from sqlalchemy.orm import Session

from .inventory import requests_view
from .models import Campaign, Character, CharacterEvent, SlotOverride, User
from .rulebooks import RULEBOOKS, Rulebook
from .rules import HIT_DICE, class_key


def apply_damage(character: Character, damage: int) -> tuple[int, int]:
    absorbed = min(damage, character.temp_hp)
    lost = min(damage - absorbed, character.hp_current)
    character.temp_hp -= absorbed
    character.hp_current -= lost
    return lost, absorbed


def character_rulebook(db: Session, character: Character) -> Rulebook:
    return RULEBOOKS[db.get(Campaign, character.campaign_id).ruleset_code]


def slot_limits(db: Session, character: Character) -> list[int]:
    override = db.get(SlotOverride, character.id)
    return override.limits if override else character_rulebook(db, character).spell_slots(character.class_name, character.level)


def slots_view(db: Session, character: Character) -> list[dict]:
    return [
        {"level": level, "maximum": maximum, "remaining": max(0, maximum - spent)}
        for level, (maximum, spent) in enumerate(zip(slot_limits(db, character), character.spent_slots, strict=True), 1)
    ]


def resources_view(db: Session, character: Character) -> dict:
    die = HIT_DICE.get(class_key(character.class_name))
    return {
        "tempHp": character.temp_hp,
        "shortRestMinimumHp": character_rulebook(db, character).short_rest_minimum_hp,
        "conditions": character.conditions,
        "slots": slots_view(db, character),
        "hitDice": {"sides": die, "remaining": character.level - character.hit_dice_spent}
        if die and character.level else None,
    }


def play_view(db: Session, character: Character, *, dm: bool) -> dict:
    events = db.execute(select(CharacterEvent, User.display_name).join(User, User.id == CharacterEvent.actor_id)
                        .where(CharacterEvent.character_id == character.id, CharacterEvent.revision <= character.revision)
                        .order_by(CharacterEvent.revision.desc()).limit(30))
    return {
        **resources_view(db, character),
        "requests": requests_view(db, character.campaign_id, character.id),
        "history": [
            {"revision": event.revision, "actor": actor, "createdAt": event.created_at.isoformat(),
             "summary": event.result["summary"] if dm else event.result.get("playerSummary", event.result["summary"]),
             "condition": event.result.get("condition")}
            for event, actor in events
        ],
    }

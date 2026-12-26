from sqlalchemy import select
from sqlalchemy.orm import Session

from .inventory import requests_view
from .models import Character, CharacterEvent, SlotOverride, User
from .rules import HIT_DICE, class_key, default_slots


def slot_limits(db: Session, character: Character) -> list[int]:
    override = db.get(SlotOverride, character.id)
    return override.limits if override else default_slots(character.class_name, character.level)


def resources_view(db: Session, character: Character) -> dict:
    die = HIT_DICE.get(class_key(character.class_name))
    return {
        "tempHp": character.temp_hp,
        "conditions": character.conditions,
        "slots": [
            {"level": level, "maximum": maximum, "remaining": max(0, maximum - spent)}
            for level, (maximum, spent) in enumerate(zip(slot_limits(db, character), character.spent_slots, strict=True), 1)
        ],
        "hitDice": {"sides": die, "remaining": character.level - character.hit_dice_spent}
        if die and character.level else None,
    }


def play_view(db: Session, character: Character) -> dict:
    events = db.execute(select(CharacterEvent, User.display_name).join(User, User.id == CharacterEvent.actor_id)
                        .where(CharacterEvent.character_id == character.id, CharacterEvent.revision <= character.revision)
                        .order_by(CharacterEvent.revision.desc()).limit(30))
    return {
        **resources_view(db, character),
        "requests": requests_view(db, character.campaign_id, character.id),
        "history": [
            {"revision": event.revision, "actor": actor, "createdAt": event.created_at.isoformat(),
             "summary": event.result["summary"], "condition": event.result.get("condition")}
            for event, actor in events
        ],
    }

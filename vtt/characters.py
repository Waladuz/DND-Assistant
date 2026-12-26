from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from .campaigns import campaign_view, require_membership
from .character_state import play_view
from .errors import VttError, invalid, not_found
from .models import (
    Campaign, Character, CharacterAccess, CharacterItem, CharacterSpell, CharacterStat, HpChange,
    ItemDefinition, Role, SlotOverride, SpellDefinition, User,
)
from .rules import ability_modifier, hp_in_range


def health_view(character: Character) -> dict:
    return {"current": character.hp_current, "maximum": character.hp_max, "revision": character.revision}


def character_summary(character: Character) -> dict:
    return {
        "id": str(character.id),
        "name": character.name,
        "kind": character.kind,
        "level": character.level,
        "className": character.class_name,
        "species": character.species,
        "hp": health_view(character),
    }


def campaign_details(db: Session, campaign_id: UUID, user: User) -> dict:
    membership = require_membership(db, campaign_id, user.id)
    campaign = db.get(Campaign, campaign_id)
    statement = select(Character).where(Character.campaign_id == campaign_id)
    if membership.role != Role.DM:
        statement = statement.where(select(CharacterAccess.character_id).where(
            CharacterAccess.campaign_id == campaign_id,
            CharacterAccess.character_id == Character.id,
            CharacterAccess.user_id == user.id,
        ).exists())
    return {
        "campaign": campaign_view(campaign, membership.role),
        "characters": [
            character_summary(character) for character in db.scalars(statement.order_by(Character.name, Character.id))
        ],
    }


def accessible_character(
    db: Session, campaign_id: UUID, character_id: UUID, actor: User, *, write: bool = False, snapshot: bool = False,
) -> tuple[Character, str]:
    membership = require_membership(db, campaign_id, actor.id, lock=write)
    if membership.role != Role.DM:
        grant = db.get(
            CharacterAccess, (campaign_id, character_id, actor.id),
            with_for_update={"read": True} if write else None,
        )
        if grant is None:
            raise not_found()
    if write and membership.role == Role.SPECTATOR:
        raise VttError(403, "forbidden", "Der Gastzugriff erlaubt nur das Lesen.")
    statement = select(Character).where(Character.campaign_id == campaign_id, Character.id == character_id)
    if write or snapshot:
        statement = statement.with_for_update(read=not write)
    character = db.scalar(statement)
    if character is None:
        raise not_found()
    return character, membership.role


def character_sheet(db: Session, campaign_id: UUID, character_id: UUID, actor: User) -> dict:
    character, role = accessible_character(db, campaign_id, character_id, actor, snapshot=True)
    campaign = db.get(Campaign, campaign_id)
    stats: dict[str, dict] = {"abilities": {}, "skills": {}, "savingThrows": {}}
    for stat in db.scalars(select(CharacterStat).where(CharacterStat.character_id == character_id)):
        if stat.kind == "ability":
            stats["abilities"][stat.code] = {"score": stat.value, "modifier": ability_modifier(stat.value)}
        else:
            group = "skills" if stat.kind == "skill" else "savingThrows"
            stats[group][stat.code] = stat.value
    items = db.execute(
        select(CharacterItem, ItemDefinition).join(ItemDefinition, ItemDefinition.id == CharacterItem.item_id)
        .where(CharacterItem.campaign_id == campaign_id, CharacterItem.character_id == character_id)
        .order_by(ItemDefinition.name, CharacterItem.id),
    ).all()
    spells = db.scalars(
        select(SpellDefinition).join(CharacterSpell, CharacterSpell.spell_id == SpellDefinition.id)
        .where(CharacterSpell.campaign_id == campaign_id, CharacterSpell.character_id == character_id)
        .order_by(SpellDefinition.level, SpellDefinition.name, SpellDefinition.id),
    ).all()
    override = db.get(SlotOverride, character_id)
    history = db.execute(
        select(HpChange, User.display_name).join(User, User.id == HpChange.actor_id)
        .where(HpChange.campaign_id == campaign_id, HpChange.character_id == character_id,
               HpChange.revision <= character.revision)
        .order_by(HpChange.revision.desc()).limit(30),
    ).all()
    return {
        **character_summary(character),
        **stats,
        "campaign": campaign_view(campaign, role),
        "canEditHp": role in (Role.DM, Role.PLAYER),
        "background": character.background,
        "experience": character.experience,
        "baseAc": character.base_ac,
        "initiative": character.initiative,
        "speed": character.speed,
        "items": [
            {"id": str(entry.id), "name": item.name, "category": item.category,
             "quantity": entry.quantity, "equipped": entry.equipped}
            for entry, item in items
        ],
        "spells": [
            {"id": str(spell.id), "name": spell.name, "level": spell.level, "school": spell.school,
             "castingTime": spell.casting_time, "range": spell.range_text, "duration": spell.duration,
             "description": spell.description}
            for spell in spells
        ],
        "slotOverride": override.limits if override else None,
        "play": play_view(db, character),
        "hpHistory": [
            {"revision": entry.revision, "previous": entry.previous_hp, "current": entry.current_hp,
             "actor": display_name, "createdAt": entry.created_at.isoformat()}
            for entry, display_name in history
        ],
    }


def change_hp(
    db: Session, campaign_id: UUID, character_id: UUID, actor: User,
    current_hp: int, expected_revision: int, operation_id: UUID,
) -> dict:
    character, _ = accessible_character(db, campaign_id, character_id, actor, write=True)
    prior = db.scalar(select(HpChange).where(
        HpChange.character_id == character_id, HpChange.actor_id == actor.id, HpChange.operation_id == operation_id,
    ))
    if prior is not None:
        if (prior.revision - 1, prior.current_hp) != (expected_revision, current_hp):
            raise VttError(409, "operation_conflict", "Diese Anfrage wurde mit anderen Werten bereits verarbeitet.")
        return health_view(character)
    if character.revision != expected_revision:
        raise VttError(409, "revision_conflict", "Der Charakter wurde inzwischen geändert.",
                       details={"hp": health_view(character)})
    if not hp_in_range(current_hp, character.hp_max):
        raise invalid(f"Die Trefferpunkte müssen zwischen 0 und {character.hp_max} liegen.")
    if current_hp == character.hp_current:
        raise invalid("Die Trefferpunkte haben sich nicht geändert.")
    db.add(HpChange(
        campaign_id=campaign_id, character_id=character_id, actor_id=actor.id, operation_id=operation_id,
        revision=character.revision + 1, previous_hp=character.hp_current, current_hp=current_hp,
        hp_max=character.hp_max,
    ))
    character.hp_current = current_hp
    character.revision += 1
    return health_view(character)

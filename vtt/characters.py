from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .advancement import form_view, learned_features
from .campaigns import campaign_view, require_membership
from .character_options import options_view, training_for
from .character_state import play_view
from .errors import VttError, invalid, not_found
from .features_2024 import progression_values
from .models import (
    Campaign, Character, CharacterAccess, CharacterEvent, CharacterItem, CharacterSpell, CharacterStat, HpChange,
    ImportRun, ItemDefinition, ItemRequest, JournalEntry, LegacyRow, MapToken, Participant, Role, SlotOverride, SpellDefinition, User,
)
from .progression import proficiency_bonus
from .rulebooks import RULEBOOKS
from .rules import ABILITIES, SKILL_ABILITIES, ability_modifier, class_key, hp_in_range


def health_view(character: Character) -> dict:
    return {"current": character.hp_current, "maximum": character.hp_max, "revision": character.revision}


def character_summary(character: Character) -> dict:
    return {
        "id": str(character.id),
        "name": character.name,
        "kind": character.kind,
        "active": character.active,
        "level": character.level,
        "className": character.class_name,
        "species": character.species,
        "hp": health_view(character),
    }


def campaign_details(db: Session, campaign_id: UUID, user: User) -> dict:
    membership = require_membership(db, campaign_id, user.id)
    campaign = db.get(Campaign, campaign_id)
    statement = select(Character).where(Character.campaign_id == campaign_id, Character.active.is_(True))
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
    grant_key = (campaign_id, character_id, actor.id)
    if membership.role != Role.DM:
        if db.get(CharacterAccess, grant_key) is None:
            raise not_found()
    if write and membership.role == Role.SPECTATOR:
        raise VttError(403, "forbidden", "Der Gastzugriff erlaubt nur das Lesen.")
    statement = select(Character).where(Character.campaign_id == campaign_id, Character.id == character_id)
    if membership.role != Role.DM:
        statement = statement.where(Character.active.is_(True))
    if write or snapshot:
        statement = statement.with_for_update(read=not write)
    character = db.scalar(statement)
    if character is None:
        raise not_found()
    if write and membership.role != Role.DM and db.get(CharacterAccess, grant_key, with_for_update={"read": True}) is None:
        raise not_found()
    return character, membership.role


def deletion_blocker(db: Session, character: Character) -> str | None:
    if db.scalar(select(LegacyRow.ordinal).join(ImportRun).where(
        ImportRun.campaign_id == character.campaign_id, LegacyRow.source_table == "character",
        LegacyRow.target_id == character.id,
    ).limit(1)) is not None:
        return "Importierte Figuren kannst du deaktivieren. So bleibt ihre Zuordnung zur Quelle erhalten."
    for model, column, label in (
        (Participant, Participant.character_id, "in einer Begegnung"),
        (MapToken, MapToken.character_id, "auf einer Battle Map"),
        (JournalEntry, JournalEntry.author_character_id, "als Autor im Journal"),
    ):
        if db.scalar(select(model.id).where(model.campaign_id == character.campaign_id, column == character.id).limit(1)):
            return f"Die Figur ist {label} hinterlegt. Du kannst sie deaktivieren."
    return None


def delete_character(db: Session, campaign_id: UUID, character_id: UUID, actor: User, revision: int) -> None:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    scope = select(Character).where(Character.campaign_id == campaign_id, Character.id == character_id)
    character = db.scalar(scope.with_for_update())
    if character is None:
        return
    if character.revision != revision:
        raise VttError(409, "revision_conflict", "Der Charakter wurde inzwischen geändert. Prüfe den aktuellen Stand.")
    if reason := deletion_blocker(db, character):
        raise VttError(409, "character_in_use", reason)
    for model in (CharacterAccess, CharacterEvent, CharacterItem, CharacterSpell, CharacterStat, HpChange, ItemRequest, SlotOverride):
        db.execute(delete(model).where(model.character_id == character_id))
    db.delete(character)


def character_sheet(db: Session, campaign_id: UUID, character_id: UUID, actor: User) -> dict:
    character, role = accessible_character(db, campaign_id, character_id, actor, snapshot=True)
    campaign = db.get(Campaign, campaign_id)
    book = RULEBOOKS[campaign.ruleset_code]
    subclass = book.selected_subclass(character.class_name, character.subclass_code)
    abilities, skill_overrides, save_overrides = {}, {}, {}
    for stat in db.scalars(select(CharacterStat).where(CharacterStat.character_id == character_id)):
        if stat.kind == "ability":
            abilities[stat.code] = {"score": stat.value, "modifier": ability_modifier(stat.value)}
        elif stat.kind == "skill":
            skill_overrides[stat.code] = stat.value
        elif stat.kind == "save":
            save_overrides[stat.code] = stat.value
    proficiency = proficiency_bonus(character.level)
    training = training_for(campaign.ruleset_code, character.class_name)
    calculated_skills = {
        skill: abilities[ability]["modifier"] + ((proficiency or 0) if skill in character.class_skills else 0)
        for skill, ability in SKILL_ABILITIES.items() if ability in abilities
    }
    calculated_saves = {
        ability: abilities[ability]["modifier"] + ((proficiency or 0) if training and ability in training.saves else 0)
        for ability in ABILITIES if ability in abilities
    }
    editing = {
        **options_view(campaign.ruleset_code), "classCode": class_key(character.class_name), "subclassCode": character.subclass_code,
        "classSkills": character.class_skills, "calculatedSkills": calculated_skills, "calculatedSaves": calculated_saves,
        "skillOverrides": skill_overrides, "saveOverrides": save_overrides,
        "deletionBlocker": deletion_blocker(db, character),
    } if role == Role.DM else None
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
        "abilities": abilities, "skills": calculated_skills | skill_overrides,
        "savingThrows": calculated_saves | save_overrides, "editing": editing,
        "campaign": campaign_view(campaign, role),
        "canEditHp": character.active and role in (Role.DM, Role.PLAYER),
        "proficiencyBonus": proficiency,
        "subclass": subclass.view() if subclass
        and (character.level or 0) >= subclass.unlock_level else None,
        "features": learned_features(book, character.class_name, character.subclass_code, character.level),
        "featureValues": progression_values(book.class_code(character.class_name), character.level or 0)
        if book.advancement_2024 else {},
        "advancement": form_view(db, character, book, abilities.get("constitution", {}).get("score"), can_apply=role == Role.DM)
        if character.active and (role == Role.DM or (role == Role.PLAYER and book.advancement_2024)) else None,
        "background": character.background,
        "experience": character.experience,
        "baseAc": character.base_ac,
        "initiative": character.initiative,
        "speed": character.speed,
        "items": [
            {"id": str(entry.id), "itemId": str(item.id), "name": item.name, "category": item.category,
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
        "play": play_view(db, character, dm=role == Role.DM),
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
    if not character.active:
        raise VttError(409, "character_inactive", "Dieser Charakter ist deaktiviert.")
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

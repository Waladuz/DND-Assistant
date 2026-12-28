from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from .errors import invalid, not_found
from .models import Campaign, Character, CharacterSpell, ItemDefinition, SpellDefinition

CATALOG_MODELS = {"items": ItemDefinition, "spells": SpellDefinition}


def catalog_scope(model, campaign_id: UUID, *, prefer_local: bool = False):
    shared = and_(model.catalog_source_id.is_(None), model.campaign_id.in_(
        select(Campaign.id).where(Campaign.catalog_shared.is_(True)),
    ))
    if prefer_local:
        local = aliased(model)
        shared = and_(shared, ~select(local.id).where(
            local.campaign_id == campaign_id, local.catalog_source_id == model.id,
        ).exists())
    return or_(model.campaign_id == campaign_id, shared)


def catalog_record(db: Session, campaign_id: UUID, model, record_id: UUID) -> ItemDefinition | SpellDefinition:
    record = db.scalar(select(model).where(model.id == record_id, catalog_scope(model, campaign_id)))
    if record is None:
        raise not_found()
    return record


def catalog_view(record: ItemDefinition | SpellDefinition, campaign_id: UUID) -> dict:
    data = {"id": str(record.id), "name": record.name, "revision": record.revision,
            "fromSharedCatalog": record.campaign_id != campaign_id}
    if isinstance(record, ItemDefinition):
        return {**data, "category": record.category}
    return {**data, "level": record.level, "school": record.school, "castingTime": record.casting_time,
            "range": record.range_text, "duration": record.duration, "description": record.description}


def use_catalog_record(db: Session, campaign_id: UUID, model, record_id: UUID) -> ItemDefinition | SpellDefinition:
    source = catalog_record(db, campaign_id, model, record_id)
    if source.campaign_id == campaign_id:
        return source

    fields = ("name", "category", "combat_data") if model is ItemDefinition else (
        "name", "level", "school", "casting_time", "range_text", "duration", "description", "combat_data",
    )
    values = {field: getattr(source, field) for field in fields}
    copy = db.scalar(insert(model).values(campaign_id=campaign_id, catalog_source_id=source.id, **values)
                     .on_conflict_do_nothing(index_elements=[model.campaign_id, model.catalog_source_id]).returning(model))
    return copy if copy is not None else db.scalar(select(model).where(
        model.campaign_id == campaign_id, model.catalog_source_id == source.id,
    ))


def assign_spell(db: Session, character: Character, spell_id: UUID) -> dict:
    spell = use_catalog_record(db, character.campaign_id, SpellDefinition, spell_id)
    assignment = db.scalar(insert(CharacterSpell).values(campaign_id=character.campaign_id,
                           character_id=character.id, spell_id=spell.id)
                           .on_conflict_do_nothing(index_elements=[CharacterSpell.character_id, CharacterSpell.spell_id])
                           .returning(CharacterSpell.id))
    if assignment is None:
        raise invalid("Dieser Zauber ist dem Charakter bereits zugeordnet.")
    return {"summary": f"Zauber zugeordnet · {spell.name}", "spellId": str(spell.id)}

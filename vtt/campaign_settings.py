from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from .campaigns import campaign_view, require_membership, require_ruleset
from .dm import revision_check
from .errors import VttError, invalid
from .models import Campaign, CampaignRulesetChange, Character, Role, SlotOverride, User
from .rulebooks import RULEBOOKS
from .rules import HIT_DICE, class_key


def settings_view(campaign: Campaign) -> dict:
    return {**campaign_view(campaign, Role.DM), "revision": campaign.revision}


def preview_ruleset_change(db: Session, campaign_id: UUID, actor: User, target_code, expected: int) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True)
    target = require_ruleset(target_code)
    campaign = db.get(Campaign, campaign_id, with_for_update={"read": True})
    revision_check(campaign, expected)
    current = RULEBOOKS[campaign.ruleset_code]
    if campaign.ruleset_code == target_code:
        raise invalid("Diese Regelversion ist bereits aktiv.")

    revisions, effects = {}, []
    characters = db.execute(select(Character, SlotOverride.limits).outerjoin(SlotOverride)
                            .where(Character.campaign_id == campaign_id).order_by(Character.name, Character.id))
    for character, override in characters:
        character_id = str(character.id)
        revisions[character_id] = character.revision
        previous = override if override is not None else current.spell_slots(character.class_name, character.level)
        next_slots = override if override is not None else target.spell_slots(character.class_name, character.level)
        slots = [{"level": level, "previous": before, "next": after}
                 for level, (before, after) in enumerate(zip(previous, next_slots, strict=True), 1) if before != after]
        notes = []
        code = class_key(character.class_name)
        option = target.selected_subclass(character.class_name, character.subclass_code)
        if target.class_code(character.class_name) not in HIT_DICE and character.kind == "pc":
            notes.append("Für diese Klasse sind manuelle Grundwerte erforderlich.")
        if code != target.class_code(character.class_name):
            notes.append("Die eingetragene Spezialisierung wird beibehalten. Die Grundwerte verwenden die Basisklasse.")
        if character.subclass_code:
            if option is None:
                notes.append("Die bisherige Subklasse ist für einen späteren Regelwechsel gespeichert.")
            elif (character.level or 0) < option.unlock_level:
                notes.append(f"{option.name} wird im Zielregelwerk auf Stufe {option.unlock_level} aktiv.")
        elif option and (character.level or 0) >= option.unlock_level:
            notes.append(f"Die Fähigkeiten von {option.name} erscheinen im Charakterbogen.")
        elif code == target.class_code(character.class_name) or target.advancement_2024:
            choices = [option.name for option in target.subclasses_for(character.class_name)
                       if (character.level or 0) >= option.unlock_level]
            if choices:
                notes.append(f"Beim nächsten Aufstieg kannst du aus diesen Subklassen wählen. {', '.join(choices)}.")
        if slots or notes:
            effects.append({"id": character_id, "name": character.name, "slots": slots, "notes": notes})
    return {"expectedRevision": campaign.revision, "characterRevisions": revisions, "targetCode": target_code,
            "targetLabel": target.label, "currentLabel": current.label, "effects": effects}


def change_ruleset(db: Session, campaign_id: UUID, actor: User, target_code, expected: int, character_revisions) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    require_ruleset(target_code)
    if not isinstance(character_revisions, dict) or any(type(value) is not int for value in character_revisions.values()):
        raise invalid("Berechne vor dem Wechsel eine Vorschau.")
    campaign = db.get(Campaign, campaign_id, with_for_update={"key_share": True})
    if campaign.ruleset_code == target_code:
        return settings_view(campaign)
    revision_check(campaign, expected)
    characters = db.scalars(select(Character).where(Character.campaign_id == campaign_id)
                            .order_by(Character.id).with_for_update()).all()
    if {str(character.id): character.revision for character in characters} != character_revisions:
        raise VttError(409, "revision_conflict", "Ein Charakter wurde inzwischen geändert. Berechne die Vorschau neu.")
    previous_code = campaign.ruleset_code
    campaign.ruleset_code = target_code
    campaign.revision += 1
    for character in characters:
        character.revision += 1
    db.add(CampaignRulesetChange(campaign_id=campaign.id, revision=campaign.revision, previous_code=previous_code,
                                 ruleset_code=target_code, actor_id=actor.id))
    return settings_view(campaign)


def set_catalog_share(db: Session, campaign_id: UUID, actor: User, shared: bool, expected: int) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    if not actor.is_admin:
        raise VttError(403, "forbidden", "Den gemeinsamen Katalog verwaltet das Betriebskonto.")
    campaign = db.get(Campaign, campaign_id, with_for_update={"key_share": True})
    if campaign.catalog_shared != shared:
        revision_check(campaign, expected)
        campaign.catalog_shared = shared
        campaign.revision += 1
    return settings_view(campaign)

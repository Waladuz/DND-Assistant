from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import encounters, rules
from .errors import VttError, invalid
from .models import BattleMap, Character, Encounter, MapToken, Monster, Participant, Role, User


def sync_tokens(db: Session, board: BattleMap, encounter: Encounter) -> bool:
    existing = db.scalars(select(Participant).where(Participant.encounter_id == encounter.id)).all()
    characters = {entry.character_id for entry in existing if entry.character_id is not None}
    participants = {entry.id for entry in existing}
    sequence = max((entry.sequence for entry in existing), default=0)
    tokens = db.execute(select(MapToken, Character, Monster).select_from(MapToken)
                        .outerjoin(Character, Character.id == MapToken.character_id)
                        .outerjoin(Monster, Monster.id == MapToken.monster_id)
                        .where(MapToken.map_id == board.id).order_by(MapToken.y, MapToken.x, MapToken.id)).all()
    added = 0
    links: list[tuple[MapToken, Participant]] = []
    for token, character, monster in tokens:
        if character is not None and (not character.active or character.id in characters):
            continue
        if monster is not None and token.participant_id in participants:
            continue
        if len(existing) + added >= 100:
            raise invalid("Eine Begegnung kann höchstens 100 Beteiligte haben.")
        added += 1
        entry = Participant(id=uuid4(), campaign_id=board.campaign_id, encounter_id=encounter.id,
                            sequence=sequence + added, label=token.name,
                            character_id=token.character_id, monster_id=token.monster_id)
        if character is not None:
            characters.add(character.id)
            entry.initiative_bonus = character.initiative
        else:
            previous = db.get(Participant, token.participant_id) if token.participant_id else None
            health = previous if previous is not None and previous.monster_id == token.monster_id else token
            entry.hp_current, entry.hp_max = health.hp_current, health.hp_max
            entry.initiative_bonus = rules.ability_modifier(monster.dexterity) if monster.dexterity is not None else None
            entry.monster_snapshot = encounters.snapshot_monster(db, monster)
            links.append((token, entry))
        db.add(entry)
    if links:
        db.flush()
        for token, entry in links:
            token.hp_current, token.hp_max = entry.hp_current, entry.hp_max
            token.participant_id = entry.id
    return bool(added)


def prepare(db: Session, board: BattleMap, actor: User) -> tuple[Encounter, bool]:
    existing = encounters.get_encounter(db, board.campaign_id, board.encounter_id, lock=True) if board.encounter_id else None
    if existing is not None and existing.status == "active":
        raise VttError(409, "encounter_status", "Beende zuerst die laufende Begegnung.")
    created = existing is None or existing.status == "finished"
    encounter = Encounter(campaign_id=board.campaign_id, name=board.name, created_by=actor.id) if created else existing
    if created:
        db.add(encounter)
        db.flush([encounter])
        board.encounter_id = encounter.id
    changed = sync_tokens(db, board, encounter)
    if created and not changed:
        raise invalid("Platziere zuerst einen aktiven Charakter oder ein Monster auf der Karte.")
    if changed and not created:
        encounter.revision += 1
    return encounter, created or changed


def view(db: Session, board: BattleMap, role: str, visible_tokens: list[MapToken], grants: set[UUID]) -> dict | None:
    if board.encounter_id is None:
        return None
    rows = db.execute(select(Encounter, Participant, Character.active).select_from(Encounter)
                      .outerjoin(Participant, Participant.encounter_id == Encounter.id)
                      .outerjoin(Character, Character.id == Participant.character_id)
                      .where(Encounter.id == board.encounter_id).order_by(*encounters.TURN_ORDER)).all()
    encounter = rows[0][0]
    current = str(rows[encounter.turn_index][1].id) if encounter.status == "active" else None
    by_character: dict[UUID, list[str]] = {}
    by_participant: dict[UUID, list[str]] = {}
    for token in visible_tokens:
        if token.character_id is not None:
            by_character.setdefault(token.character_id, []).append(str(token.id))
        elif token.participant_id is not None:
            by_participant.setdefault(token.participant_id, []).append(str(token.id))

    entries = []
    for _, participant, active in rows:
        if participant is None:
            continue
        token_ids = (by_character.get(participant.character_id, []) if participant.character_id is not None
                     else by_participant.get(participant.id, []))
        if role != Role.DM and not token_ids:
            continue
        can_roll = (role == Role.PLAYER and participant.character_id in grants and active is True
                    and encounter.status == "draft" and participant.initiative is None)
        entries.append({"id": str(participant.id), "name": participant.label, "initiative": participant.initiative,
                        "canRoll": can_roll, "active": active is not False, "tokenIds": token_ids})
    return {"id": str(encounter.id), "status": encounter.status, "revision": encounter.revision,
            "round": encounter.round_number, "participants": entries,
            "currentTurn": current if any(entry["id"] == current for entry in entries) else None}

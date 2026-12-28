from uuid import UUID, uuid4

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import rules
from .campaigns import require_membership
from .dm import action_views, encounter_summary, revision_check
from .errors import VttError, invalid, not_found
from .identity import validated_label
from .models import Character, CharacterStat, Encounter, EncounterOperation, MapToken, Monster, Participant, User
from .play import integer, uuid_value

COMMANDS = {
    "add": {"kind", "subjectId", "quantity"}, "remove": {"participantId"},
    "initiative": {"participantId", "value"}, "roll_missing": set(), "start": set(), "advance": set(),
    "finish": set(), "monster_hp": {"participantId", "current"}, "rename": {"name"},
}
DRAFT_COMMANDS = {"add", "remove", "initiative", "roll_missing", "start", "rename"}
TURN_ORDER = (Participant.initiative.desc().nulls_last(), Participant.sequence)


def create_encounter(db: Session, campaign_id: UUID, actor: User, encounter_id: UUID, name) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    name = validated_label(name, "Der Begegnungsname", 120)
    encounter = db.scalar(insert(Encounter).values(id=encounter_id, campaign_id=campaign_id, name=name,
                                                   created_by=actor.id)
                          .on_conflict_do_nothing(index_elements=[Encounter.id]).returning(Encounter))
    if encounter is None:
        encounter = get_encounter(db, campaign_id, encounter_id)
        if (encounter.created_by, encounter.name) != (actor.id, name):
            raise VttError(409, "operation_conflict", "Diese Begegnung wurde bereits mit anderen Werten angelegt.")
    return encounter_summary(encounter)


def get_encounter(db: Session, campaign_id: UUID, encounter_id: UUID, *, lock: bool = False) -> Encounter:
    encounter = db.scalar(select(Encounter).where(Encounter.id == encounter_id, Encounter.campaign_id == campaign_id)
                          .with_for_update(read=not lock))
    if encounter is None:
        raise not_found()
    return encounter


def encounter_view(db: Session, encounter: Encounter) -> dict:
    participants = db.execute(select(Participant, Character.hp_current, Character.hp_max, Character.active)
                              .outerjoin(Character, Character.id == Participant.character_id)
                              .where(Participant.encounter_id == encounter.id)
                              .order_by(*TURN_ORDER)).all()
    values = [
        {"id": str(participant.id), "name": participant.label, "initiative": participant.initiative,
         "bonus": participant.initiative_bonus, "characterId": str(participant.character_id) if participant.character_id else None,
         "kind": "character" if participant.character_id else "monster",
         "active": active if participant.character_id else True,
         "hpCurrent": current if participant.character_id else participant.hp_current,
         "hpMax": maximum if participant.character_id else participant.hp_max,
         "monster": participant.monster_snapshot}
        for participant, current, maximum, active in participants
    ]
    return {**encounter_summary(encounter), "revision": encounter.revision, "participants": values,
            "currentTurn": values[encounter.turn_index]["id"] if encounter.status == "active" else None}


def read_encounter(db: Session, campaign_id: UUID, encounter_id: UUID, actor: User) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True)
    return encounter_view(db, get_encounter(db, campaign_id, encounter_id))


def snapshot_monster(db: Session, monster: Monster) -> dict:
    return {"armorClass": monster.armor_class, "speed": monster.speed, "actions": action_views(db, monster.id)}


def add_participants(db: Session, encounter: Encounter, kind, subject_id: UUID, quantity: int) -> None:
    count, sequence = db.execute(select(func.count(), func.coalesce(func.max(Participant.sequence), 0))
                                 .where(Participant.encounter_id == encounter.id)).one()
    if count + quantity > 100:
        raise invalid("Eine Begegnung kann höchstens 100 Beteiligte haben.")
    base = {"campaign_id": encounter.campaign_id, "encounter_id": encounter.id}
    if kind == "character":
        if quantity != 1:
            raise invalid("Ein Charakter kann einmal pro Begegnung teilnehmen.")
        character = db.scalar(select(Character).where(Character.id == subject_id, Character.active.is_(True),
                                                       Character.campaign_id == encounter.campaign_id).with_for_update(read=True))
        if character is None:
            raise not_found()
        if db.scalar(select(Participant.id).where(Participant.encounter_id == encounter.id,
                                                 Participant.character_id == character.id)) is not None:
            raise invalid("Dieser Charakter nimmt bereits teil.")
        db.add(Participant(**base, sequence=sequence + 1, character_id=character.id, label=character.name,
                           initiative_bonus=character.initiative))
    elif kind == "monster":
        monster = db.scalar(select(Monster).where(Monster.id == subject_id, Monster.campaign_id == encounter.campaign_id)
                            .with_for_update(read=True))
        if monster is None:
            raise not_found()
        snapshot = snapshot_monster(db, monster)
        bonus = rules.ability_modifier(monster.dexterity) if monster.dexterity is not None else None
        for index in range(1, quantity + 1):
            db.add(Participant(**base, id=uuid4(), sequence=sequence + index, monster_id=monster.id,
                               label=f"{monster.name} · {sequence + index}", hp_current=monster.hp_max,
                               hp_max=monster.hp_max, initiative_bonus=bonus,
                               monster_snapshot=snapshot))
    else:
        raise invalid("Wähle einen Charakter oder ein Monster.")


def get_participant(db: Session, encounter: Encounter, value) -> Participant:
    participant = db.scalar(select(Participant).where(Participant.encounter_id == encounter.id,
                                                       Participant.id == uuid_value(value)))
    if participant is None:
        raise not_found()
    return participant


def roll_initiative(db: Session, participant: Participant, die: int | None = None) -> None:
    bonus = participant.initiative_bonus
    if bonus is None:
        if participant.character_id is not None:
            character = db.get(Character, participant.character_id)
            bonus = character.initiative
            stat = db.get(CharacterStat, (character.id, "ability", "dexterity")) if bonus is None else None
            dexterity = stat.value if stat is not None else None
        else:
            dexterity = db.scalar(select(Monster.dexterity).where(Monster.id == participant.monster_id))
        if bonus is None:
            bonus = rules.ability_modifier(dexterity) if dexterity is not None else 0
    participant.initiative_bonus = bonus
    participant.initiative = (rules.roll_die(20) if die is None else die) + bonus


def roll_missing(db: Session, encounter: Encounter) -> None:
    for participant in db.scalars(select(Participant).where(
        Participant.encounter_id == encounter.id, Participant.initiative.is_(None),
    ).order_by(Participant.sequence)):
        roll_initiative(db, participant)


def execute(db: Session, encounter: Encounter, action: str, payload: dict) -> None:
    allowed_status = "draft" if action in DRAFT_COMMANDS else "active"
    if encounter.status != allowed_status:
        raise VttError(409, "encounter_status", "Die Aktion ist in diesem Begegnungsstatus nicht verfügbar.")
    match action:
        case "add":
            add_participants(db, encounter, payload["kind"], uuid_value(payload["subjectId"]),
                             integer(payload["quantity"], 1, 12, "Anzahl"))
        case "remove":
            participant = get_participant(db, encounter, payload["participantId"])
            if participant.monster_id:
                # All boards keep the last encounter health if the draft participant is removed.
                db.execute(update(MapToken).where(MapToken.campaign_id == encounter.campaign_id,
                                                 MapToken.participant_id == participant.id)
                           .values(participant_id=None, hp_current=participant.hp_current, hp_max=participant.hp_max))
            db.delete(participant)
        case "initiative":
            participant = get_participant(db, encounter, payload["participantId"])
            participant.initiative = integer(payload["value"], -1000, 1000, "Initiative")
        case "roll_missing":
            roll_missing(db, encounter)
        case "rename":
            encounter.name = validated_label(payload["name"], "Der Begegnungsname", 120)
        case "start":
            roster = db.scalars(select(func.coalesce(Character.active, True)).select_from(Participant)
                                .outerjoin(Character, Character.id == Participant.character_id)
                                .where(Participant.encounter_id == encounter.id)).all()
            if not roster:
                raise invalid("Füge vor dem Start mindestens einen Beteiligten hinzu.")
            if not all(roster):
                raise invalid("Entferne oder reaktiviere deaktivierte Figuren vor dem Start.")
            roll_missing(db, encounter)
            encounter.status, encounter.round_number, encounter.turn_index = "active", 1, 0
        case "advance":
            active = db.scalars(select(func.coalesce(Character.active, True)).select_from(Participant)
                                .outerjoin(Character, Character.id == Participant.character_id)
                                .where(Participant.encounter_id == encounter.id)
                                .order_by(*TURN_ORDER)).all()
            for step in range(1, len(active) + 1):
                rounds, index = divmod(encounter.turn_index + step, len(active))
                if active[index]:
                    encounter.round_number += rounds
                    encounter.turn_index = index
                    break
            else:
                raise invalid("Alle Beteiligten dieser Begegnung sind deaktiviert.")
        case "finish":
            encounter.status = "finished"
        case "monster_hp":
            participant = get_participant(db, encounter, payload["participantId"])
            if participant.monster_id is None:
                raise invalid("Ändere die Trefferpunkte eines Charakters in seinem Bogen.")
            participant.hp_current = integer(payload["current"], 0, participant.hp_max, "Trefferpunkte")


def command(db: Session, campaign_id: UUID, encounter_id: UUID, actor: User, operation_id: UUID,
            expected: int, action, payload) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    if not isinstance(action, str) or action not in COMMANDS or not isinstance(payload, dict) or set(payload) != COMMANDS[action]:
        raise invalid("Unbekannte Aktion oder ungültige Eingabefelder.")
    encounter = get_encounter(db, campaign_id, encounter_id, lock=True)
    inputs = {"action": action, "payload": payload, "revision": expected}
    prior = db.get(EncounterOperation, (encounter_id, actor.id, operation_id))
    if prior is not None:
        if prior.inputs != inputs:
            raise VttError(409, "operation_conflict", "Diese Aktion wurde bereits mit anderen Werten ausgeführt.")
        return encounter_view(db, encounter)
    revision_check(encounter, expected)
    execute(db, encounter, action, payload)
    encounter.revision += 1
    db.add(EncounterOperation(encounter_id=encounter_id, actor_id=actor.id, operation_id=operation_id, inputs=inputs))
    db.flush()
    return encounter_view(db, encounter)

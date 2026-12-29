from uuid import UUID, uuid4

from sqlalchemy import and_, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, load_only

from . import encounters, map_combat, map_fog, map_initiative
from .campaigns import campaign_view, require_membership
from .dm import revision_check
from .errors import VttError, invalid, not_found
from .identity import validated_label
from .map_images import Raster
from .models import (
    BattleMap, Campaign, Character, CharacterAccess, Encounter, MapImage, MapOperation, MapToken, Membership, Monster,
    Participant, Role, TokenPortrait, User,
)
from .play import boolean, integer, uuid_value

ENCOUNTER_ACTIONS = {"start_combat": "start", "advance_combat": "advance", "finish_combat": "finish"}
FIELDS = {
    "move": {"tokenId", "x", "y"},
    "add_token": {"kind", "subjectId"},
    "remove_token": {"tokenId"},
    "attack": {"tokenId", "targetId", "profileId", "profileRevision"},
    "save_attack_profile": {"tokenId", "profileId", "profileRevision", "name", "kind", "attackBonus", "damage",
                            "rangeCells", "itemId", "spellId"},
    "remove_attack_profile": {"tokenId", "profileId", "profileRevision"},
    "set_token_hp": {"tokenId", "current"},
    "settings": {"name", "cellWidth", "cellHeight", "originX", "originY", "gridVisible", "snap", "published"},
    "fog_settings": {"enabled"},
    "fog_radius": {"radius"},
    "fog_area": {"x0", "y0", "x1", "y1", "revealed"},
    "fog_reset": set(),
    "prepare_combat": set(),
    "roll_initiative": {"participantId", "roll"},
    **{action: {"encounterId"} for action in ENCOUNTER_ACTIONS},
}
ATTACK_MODIFIERS = {"bonusDamage", "manualDamage", "manualRoll", "saveBonus", "slotLevel"}
OPTIONAL_FIELDS = {
    "attack": ATTACK_MODIFIERS,
    "save_attack_profile": {"saveAbility", "saveDc", "halfOnSuccess"},
}
TOKEN_LIMIT = 100
TOKEN_PORTRAIT_MATCH = and_(
    TokenPortrait.campaign_id == MapToken.campaign_id,
    or_(TokenPortrait.character_id == MapToken.character_id, TokenPortrait.monster_id == MapToken.monster_id),
)


def map_summary(board: BattleMap) -> dict:
    return {"id": str(board.id), "name": board.name, "published": board.published}


def list_maps(db: Session, campaign_id: UUID, actor: User) -> dict:
    membership = require_membership(db, campaign_id, actor.id)
    statement = select(BattleMap).where(BattleMap.campaign_id == campaign_id)
    if membership.role != Role.DM:
        statement = statement.where(BattleMap.published.is_(True))
    campaign = db.get(Campaign, campaign_id)
    encounters = []
    if membership.role == Role.DM:
        encounters = [
            {"id": str(encounter_id), "name": name} for encounter_id, name in db.execute(
                select(Encounter.id, Encounter.name).where(Encounter.campaign_id == campaign_id)
                .order_by(Encounter.name, Encounter.id),
            )
        ]
    return {"campaign": campaign_view(campaign, membership.role),
            "maps": [map_summary(board) for board in db.scalars(statement.order_by(BattleMap.name, BattleMap.id))],
            "encounters": encounters}


def lock_map_campaign(db: Session, campaign_id: UUID, *, change_portraits: bool = False) -> None:
    # Placements share this lock. Portrait updates hold it exclusively while updating all affected maps.
    db.execute(select(Campaign.id).where(Campaign.id == campaign_id).with_for_update(
        read=not change_portraits, key_share=change_portraits,
    ))


def access_map(db: Session, campaign_id: UUID, map_id: UUID, actor: User, *,
               write: bool = False, lock_snapshot: bool = False) -> tuple[BattleMap, str]:
    membership = require_membership(db, campaign_id, actor.id, lock=write)
    if write:
        lock_map_campaign(db, campaign_id)
    statement = select(BattleMap).where(BattleMap.campaign_id == campaign_id, BattleMap.id == map_id)
    if membership.role != Role.DM:
        statement = statement.where(BattleMap.published.is_(True))
    if write or lock_snapshot:
        statement = statement.with_for_update(read=not write)
    board = db.scalar(statement)
    if board is None:
        raise not_found()
    return board, membership.role


def player_grants(db: Session, board: BattleMap, actor: User, role: str) -> set[UUID]:
    return set(db.scalars(select(CharacterAccess.character_id).where(
        CharacterAccess.campaign_id == board.campaign_id, CharacterAccess.user_id == actor.id,
    ))) if role == Role.PLAYER else set()


def token_visible(token: MapToken, grants: set[UUID], visibility: map_fog.Visibility) -> bool:
    return token.character_id in grants or visibility.reveals(token.x, token.y)


def map_view(db: Session, board: BattleMap, actor: User, role: str) -> dict:
    grants = player_grants(db, board, actor, role)
    path = f"/campaigns/{board.campaign_id}/maps/{board.id}"
    statement = (select(MapToken, TokenPortrait.id, TokenPortrait.revision, Character, Participant)
                 .select_from(MapToken).outerjoin(TokenPortrait, TOKEN_PORTRAIT_MATCH)
                 .outerjoin(Character, Character.id == MapToken.character_id)
                 .outerjoin(Participant, map_combat.participant_match(board))
                 .options(load_only(Character.hp_current, Character.hp_max, Character.temp_hp, Character.campaign_id,
                                    Character.level, Character.class_name, Character.revision, Character.active,
                                    Character.spent_slots),
                          load_only(Participant.hp_current, Participant.hp_max))
                 .where(MapToken.map_id == board.id).order_by(MapToken.name, MapToken.id))
    if role != Role.DM:
        statement = statement.where(or_(MapToken.character_id.is_(None), Character.active.is_(True)))
    rows = db.execute(statement).all()
    if role != Role.DM and board.fog_enabled:
        visibility = map_fog.visibility(board)
        rows = [row for row in rows if token_visible(row[0], grants, visibility)]
    controlled = [
        (token, character) for token, _, _, character, _ in rows
        if (role == Role.DM or token.character_id in grants) and (character is None or character.active)
    ]
    profiles = map_combat.profiles_for(db, board.campaign_id, controlled, dm=role == Role.DM)
    tokens = []
    for token, portrait_id, revision, character, participant in rows:
        can_control = role == Role.DM or token.character_id in grants
        active = character is None or character.active
        current, maximum = map_combat.health(token, character, participant)
        view = {"id": str(token.id), "name": token.name, "x": token.x, "y": token.y, "revision": token.revision,
                "kind": "character" if character else "monster", "defeated": current == 0, "active": active,
                "portraitPath": f"{path}/portraits/{portrait_id}/{revision}" if portrait_id else None,
                "canMove": can_control and active, "attacks": profiles.get(token.id, []),
                "hp": {"current": current, "maximum": maximum, "temporary": character.temp_hp if character else 0}
                if can_control else None}
        if role == Role.DM:
            view["characterId"] = str(token.character_id) if token.character_id else None
        tokens.append(view)
    fog: dict[str, bool | int | str | None] = {"enabled": board.fog_enabled, "revealRadius": board.fog_reveal_radius}
    if role == Role.DM:
        fog["overlayPath"] = f"{path}/fog?revision={board.fog_revision}" if board.fog_enabled else None
    return {
        **map_summary(board), "width": board.width, "height": board.height, "revision": board.revision,
        "role": role, "imagePath": f"{path}/image" if role == Role.DM else f"{path}/image?fog={board.fog_revision}",
        "fog": fog,
        "initiative": map_initiative.view(db, board, role, [row[0] for row in rows], grants),
        "grid": {"cellWidth": board.cell_width, "cellHeight": board.cell_height, "originX": board.origin_x,
                 "originY": board.origin_y, "visible": board.grid_visible, "snap": board.snap},
        "tokens": tokens,
    }


def read_map(db: Session, campaign_id: UUID, map_id: UUID, actor: User) -> dict:
    board, role = access_map(db, campaign_id, map_id, actor, lock_snapshot=True)
    return map_view(db, board, actor, role)


def read_map_image(db: Session, campaign_id: UUID, map_id: UUID, actor: User) -> bytes:
    board, role = access_map(db, campaign_id, map_id, actor, lock_snapshot=True)
    if role != Role.DM and board.fog_enabled and board.fog_mask is None:
        return map_fog.player_image((board.width, board.height), None, None)
    original = db.get(MapImage, map_id)
    if original is None:
        raise not_found()
    if role != Role.DM and board.fog_enabled:
        return map_fog.player_image((board.width, board.height), original.data, board.fog_mask)
    return original.data


def read_fog_overlay(db: Session, campaign_id: UUID, map_id: UUID, actor: User) -> bytes:
    board, role = access_map(db, campaign_id, map_id, actor, lock_snapshot=True)
    if role != Role.DM or not board.fog_enabled:
        raise not_found()
    return map_fog.dm_overlay((board.width, board.height), board.fog_mask)


def read_token_portrait(db: Session, campaign_id: UUID, map_id: UUID, actor: User,
                        portrait_id: UUID, revision: int) -> bytes:
    board, role = access_map(db, campaign_id, map_id, actor, lock_snapshot=True)
    statement = select(MapToken).join(TokenPortrait, TOKEN_PORTRAIT_MATCH).where(
        MapToken.map_id == board.id, TokenPortrait.id == portrait_id, TokenPortrait.revision == revision,
    )
    if role != Role.DM:
        statement = statement.outerjoin(Character, Character.id == MapToken.character_id).where(
            or_(MapToken.character_id.is_(None), Character.active.is_(True)),
        )
    if role != Role.DM and board.fog_enabled:
        grants = player_grants(db, board, actor, role)
        visibility = map_fog.visibility(board)
        if not any(token_visible(token, grants, visibility) for token in db.scalars(statement)):
            raise not_found()
    elif db.scalar(statement.limit(1)) is None:
        raise not_found()
    data = db.scalar(select(TokenPortrait.data).where(TokenPortrait.campaign_id == campaign_id,
                                                      TokenPortrait.id == portrait_id, TokenPortrait.revision == revision))
    if data is None:
        raise not_found()
    return data


def bump_map_revisions_for_portraits(db: Session, campaign_id: UUID, portrait_ids: list[UUID]) -> list[tuple[UUID, bool]]:
    map_ids = select(MapToken.map_id).join(TokenPortrait, TOKEN_PORTRAIT_MATCH).where(TokenPortrait.id.in_(portrait_ids))
    return list(db.execute(update(BattleMap).where(
        BattleMap.campaign_id == campaign_id, BattleMap.id.in_(map_ids),
    ).values(revision=BattleMap.revision + 1).returning(BattleMap.id, BattleMap.published)).tuples())


def save_token_portrait(db: Session, campaign_id: UUID, map_id: UUID, actor: User, token_id: UUID,
                        raster: Raster) -> tuple[dict, list[tuple[UUID, bool]]]:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    lock_map_campaign(db, campaign_id, change_portraits=True)
    board, role = access_map(db, campaign_id, map_id, actor, write=True)
    token = get_token(db, board, token_id)
    subject = TokenPortrait.character_id if token.character_id is not None else TokenPortrait.monster_id
    portrait = db.scalar(select(TokenPortrait).where(
        TokenPortrait.campaign_id == campaign_id, subject == (token.character_id or token.monster_id),
    ))
    if portrait is None:
        portrait = TokenPortrait(campaign_id=campaign_id, character_id=token.character_id,
                                 monster_id=token.monster_id, data=raster.data)
        db.add(portrait)
    elif portrait.data == raster.data:
        return map_view(db, board, actor, role), []
    else:
        portrait.data = raster.data
        portrait.revision += 1
    db.flush()
    affected = bump_map_revisions_for_portraits(db, campaign_id, [portrait.id])
    return map_view(db, board, actor, role), affected


def grid_coord(value: int, limit: int, cell: int, origin: int) -> int:
    return max(0, min(limit - 1, origin + ((value - origin) // cell) * cell + cell // 2))


def open_position(board: BattleMap, occupied: set[tuple[int, int]]) -> tuple[int, int]:
    for y in range(board.cell_height // 2, max(board.height, board.cell_height), board.cell_height):
        for x in range(board.cell_width // 2, max(board.width, board.cell_width), board.cell_width):
            point = (grid_coord(x, board.width, board.cell_width, board.origin_x),
                     grid_coord(y, board.height, board.cell_height, board.origin_y))
            if point not in occupied:
                return point
    return min(board.width - 1, board.width // 2), min(board.height - 1, board.height // 2)


def seed_encounter_tokens(db: Session, board: BattleMap) -> int:
    if board.encounter_id is None:
        return 0
    participants = db.scalars(select(Participant).outerjoin(Character, Character.id == Participant.character_id).where(
        Participant.campaign_id == board.campaign_id, Participant.encounter_id == board.encounter_id,
        or_(Participant.character_id.is_(None), Character.active.is_(True)),
    ).order_by(Participant.sequence).limit(TOKEN_LIMIT)).all()
    occupied: set[tuple[int, int]] = set()
    for participant in participants:
        x, y = open_position(board, occupied)
        occupied.add((x, y))
        db.execute(insert(MapToken).values(
            id=uuid4(), campaign_id=board.campaign_id, map_id=board.id, name=participant.label,
            character_id=participant.character_id, monster_id=participant.monster_id, x=x, y=y,
            participant_id=participant.id if participant.monster_id else None,
            hp_current=participant.hp_current, hp_max=participant.hp_max,
        ))
    return len(participants)


def create_board(db: Session, campaign_id: UUID, map_id: UUID, name: str, raster: Raster, *,
                 cell_width: int, cell_height: int, encounter_id: UUID | None = None,
                 legacy_ordinal: int | None = None, actor_id: UUID | None = None) -> tuple[BattleMap, int]:
    if encounter_id is not None:
        encounters.get_encounter(db, campaign_id, encounter_id)
    board = db.scalar(insert(BattleMap).values(
        id=map_id, campaign_id=campaign_id, encounter_id=encounter_id, name=name, width=raster.width,
        height=raster.height, cell_width=cell_width, cell_height=cell_height, legacy_ordinal=legacy_ordinal,
        created_by=actor_id,
    ).on_conflict_do_nothing(index_elements=[BattleMap.id]).returning(BattleMap))
    if board is None:
        existing = db.scalar(select(BattleMap).where(BattleMap.id == map_id, BattleMap.campaign_id == campaign_id))
        image = db.get(MapImage, map_id) if existing else None
        if (existing and existing.created_by == actor_id and existing.name == name
                and existing.encounter_id == encounter_id and image and image.data == raster.data):
            return existing, 0
        raise VttError(409, "operation_conflict", "Diese Kartenanlage wurde bereits verarbeitet.")
    db.execute(insert(MapImage).values(map_id=map_id, data=raster.data))
    return board, seed_encounter_tokens(db, board)


def upload_board(db: Session, campaign_id: UUID, actor: User, map_id: UUID, name, raster: Raster,
                 encounter_id: UUID | None) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    lock_map_campaign(db, campaign_id)
    title = validated_label(name, "Der Kartenname", 120)
    board, _ = create_board(db, campaign_id, map_id, title, raster, cell_width=40, cell_height=40,
                            encounter_id=encounter_id, actor_id=actor.id)
    return map_summary(board)


def require_token_control(db: Session, token: MapToken, actor: User, role: str, *, lock: bool = True,
                          visibility: map_fog.Visibility | None = None) -> None:
    if role == Role.DM:
        return
    if role != Role.PLAYER or token.character_id is None or db.get(
        CharacterAccess, (token.campaign_id, token.character_id, actor.id), with_for_update={"read": True} if lock else None,
    ) is None:
        if visibility is not None and not visibility.reveals(token.x, token.y):
            raise not_found()
        raise VttError(403, "forbidden", "Du darfst diesen Token nicht steuern.")


def has_player_controller(db: Session, token: MapToken) -> bool:
    if token.character_id is None:
        return False
    return db.scalar(select(CharacterAccess.character_id).join(Membership, and_(
        Membership.campaign_id == CharacterAccess.campaign_id, Membership.user_id == CharacterAccess.user_id,
    )).where(CharacterAccess.campaign_id == token.campaign_id, CharacterAccess.character_id == token.character_id,
             Membership.role == Role.PLAYER).limit(1)) is not None


def move_token(db: Session, board: BattleMap, actor: User, role: str, data: dict, expected: int) -> bool:
    token = get_token(db, board, uuid_value(data["tokenId"]))
    if token.character_id and not db.scalar(select(Character.active).where(
        Character.id == token.character_id,
    ).with_for_update(read=True)):
        raise not_found()
    visibility = map_fog.visibility(board) if role != Role.DM else None
    require_token_control(db, token, actor, role, visibility=visibility)
    revision_check(token, expected)
    x = integer(data["x"], 0, board.width - 1, "X")
    y = integer(data["y"], 0, board.height - 1, "Y")
    if board.snap:
        x = grid_coord(x, board.width, board.cell_width, board.origin_x)
        y = grid_coord(y, board.height, board.cell_height, board.origin_y)
    if (x, y) == (token.x, token.y):
        return False
    if visibility is not None and not visibility.reveals(x, y):
        if not board.fog_reveal_radius:
            raise invalid("Das Zielfeld liegt im Nebel. Die Spielleitung kann es aufdecken.")
        left, top, right, bottom = map_fog.area_around(board, token.x, token.y, 1)
        if not (left <= x < right and top <= y < bottom):
            raise invalid("Bewege deine Figur auf ein benachbartes Feld, um den Nebel aufzudecken.")
    if board.fog_enabled and board.fog_reveal_radius and (role == Role.PLAYER or has_player_controller(db, token)):
        current_visibility = visibility if visibility is not None else map_fog.visibility(board)
        if map_fog.reveal_around(board, current_visibility.mask, x, y):
            board.fog_revision += 1
    token.x, token.y = x, y
    token.revision += 1
    return True


def get_token(db: Session, board: BattleMap, token_id: UUID) -> MapToken:
    token = db.scalar(select(MapToken).where(MapToken.id == token_id, MapToken.map_id == board.id))
    if token is None:
        raise not_found()
    return token


def add_token(db: Session, board: BattleMap, kind, value) -> None:
    subject_id = uuid_value(value)
    if kind == "character":
        model = Character
    elif kind == "monster":
        model = Monster
    else:
        raise invalid("Wähle einen Charakter oder ein Monster.")
    statement = select(model).where(model.id == subject_id, model.campaign_id == board.campaign_id)
    if model is Character:
        statement = statement.where(Character.active.is_(True)).with_for_update(read=True)
    subject = db.scalar(statement)
    if subject is None:
        raise not_found()
    positions = db.execute(select(MapToken.x, MapToken.y).where(MapToken.map_id == board.id)).tuples().all()
    if len(positions) >= TOKEN_LIMIT:
        raise invalid("Auf eine Karte passen höchstens 100 Tokens.")
    x, y = open_position(board, set(positions))
    maximum = subject.hp_max if kind == "monster" else None
    db.add(MapToken(map_id=board.id, campaign_id=board.campaign_id, name=subject.name, x=x, y=y,
                    character_id=subject_id if kind == "character" else None,
                    monster_id=subject_id if kind == "monster" else None, hp_current=maximum, hp_max=maximum))


def edit_settings(board: BattleMap, data: dict) -> None:
    board.name = validated_label(data["name"], "Der Kartenname", 120)
    board.cell_width = integer(data["cellWidth"], 4, 512, "Rasterbreite")
    board.cell_height = integer(data["cellHeight"], 4, 512, "Rasterhöhe")
    board.origin_x = integer(data["originX"], 0, board.cell_width - 1, "Rasterursprung X")
    board.origin_y = integer(data["originY"], 0, board.cell_height - 1, "Rasterursprung Y")
    board.grid_visible, board.snap, board.published = (
        boolean(data["gridVisible"]), boolean(data["snap"]), boolean(data["published"]),
    )


def maps_with_tokens(db: Session, campaign_id: UUID, match) -> list[tuple[UUID, bool]]:
    return list(db.execute(select(BattleMap.id, BattleMap.published).where(
        BattleMap.campaign_id == campaign_id,
        BattleMap.id.in_(select(MapToken.map_id).where(MapToken.campaign_id == campaign_id, match)),
    )).tuples())


def maps_for_character(db: Session, campaign_id: UUID, character_id: UUID) -> list[tuple[UUID, bool]]:
    return maps_with_tokens(db, campaign_id, MapToken.character_id == character_id)


def maps_for_encounter(db: Session, campaign_id: UUID, encounter_id: UUID) -> list[tuple[UUID, bool]]:
    return list(db.execute(select(BattleMap.id, BattleMap.published).where(
        BattleMap.campaign_id == campaign_id, BattleMap.encounter_id == encounter_id,
    )).tuples())


def change_initiative(db: Session, board: BattleMap, actor: User, role: str, action: str, data: dict, expected: int) -> UUID:
    if board.encounter_id is None:
        raise not_found()
    encounter = encounters.get_encounter(db, board.campaign_id, board.encounter_id, lock=True)
    if action == "roll_initiative":
        if role != Role.PLAYER:
            raise VttError(403, "forbidden", "Diese Aktion steht Spielern für ihre freigegebenen Figuren zur Verfügung.")
        participant = encounters.get_participant(db, encounter, data["participantId"])
        if participant.character_id is None:
            raise not_found()
        token = db.scalar(select(MapToken).join(Character, Character.id == MapToken.character_id).where(
            MapToken.map_id == board.id, MapToken.character_id == participant.character_id, Character.active.is_(True),
        ).limit(1))
        if token is None:
            raise not_found()
        require_token_control(db, token, actor, role, visibility=map_fog.visibility(board))
        if encounter.status != "draft" or participant.initiative is not None:
            raise VttError(409, "initiative_set", "Die Initiative dieser Figur steht bereits fest.")
        die = None if data["roll"] is None else integer(data["roll"], 1, 20, "W20-Ergebnis")
        encounters.roll_initiative(db, participant, die)
    else:
        if uuid_value(data["encounterId"]) != encounter.id:
            raise VttError(409, "revision_conflict", "Die Begegnung auf der Karte wurde inzwischen gewechselt.")
        revision_check(encounter, expected)
        if action == "start_combat" and encounter.status == "draft":
            map_initiative.sync_tokens(db, board, encounter)
        encounters.execute(db, encounter, ENCOUNTER_ACTIONS[action], {})
    encounter.revision += 1
    return encounter.id


def command(db: Session, campaign_id: UUID, map_id: UUID, actor: User, operation_id: UUID,
            expected: int, action, payload) -> tuple[dict, list[tuple[UUID, bool]]]:
    if not isinstance(action, str) or action not in FIELDS or not isinstance(payload, dict):
        raise invalid("Unbekannte Kartenaktion oder ungültige Felder.")
    required = FIELDS[action]
    allowed = required | OPTIONAL_FIELDS.get(action, set())
    if not required <= payload.keys() <= allowed:
        raise invalid("Unbekannte Kartenaktion oder ungültige Felder.")
    board, role = access_map(db, campaign_id, map_id, actor, write=True)
    if role == Role.SPECTATOR or (role != Role.DM and action not in ("move", "attack", "roll_initiative")):
        raise VttError(403, "forbidden", "Diese Kartenaktion ist der Spielleitung vorbehalten.")
    if action == "attack" and role == Role.PLAYER:
        visibility = map_fog.visibility(board)
        attacker = get_token(db, board, uuid_value(payload["tokenId"]))
        require_token_control(db, attacker, actor, role, lock=False, visibility=visibility)
        if not db.scalar(select(Character.active).where(Character.id == attacker.character_id)):
            raise not_found()
        target = get_token(db, board, uuid_value(payload["targetId"]))
        if not visibility.reveals(target.x, target.y):
            raise not_found()
        if target.monster_id is None:
            raise VttError(403, "forbidden", "Spieler können Monster auf der Karte angreifen.")
    inputs = {"action": action, "payload": payload, "revision": expected}
    previous = db.get(MapOperation, (map_id, actor.id, operation_id))
    if previous:
        if previous.inputs != inputs:
            raise VttError(409, "operation_conflict", "Diese Kartenaktion wurde bereits mit anderen Werten ausgeführt.")
        view = {"attack": map_combat.attack_view(previous.result, dm=role == Role.DM)} if previous.result else {}
        return {**map_view(db, board, actor, role), **view}, []
    was_published = board.published
    changed = True
    result = None
    related = None
    changed_encounter = None
    if action == "move":
        changed = move_token(db, board, actor, role, payload, expected)
    elif action == "roll_initiative" or action in ENCOUNTER_ACTIONS:
        changed_encounter = change_initiative(db, board, actor, role, action, payload, expected)
    else:
        revision_check(board, expected)
        match action:
            case "prepare_combat":
                encounter, changed = map_initiative.prepare(db, board, actor)
                if changed:
                    changed_encounter = encounter.id
            case "settings":
                edit_settings(board, payload)
            case "fog_settings":
                enabled = boolean(payload["enabled"])
                changed = enabled != board.fog_enabled
                board.fog_enabled = enabled
            case "fog_radius":
                radius = integer(payload["radius"], 0, 8, "Sichtradius")
                changed = radius != board.fog_reveal_radius
                board.fog_reveal_radius = radius
            case "fog_area":
                changed = map_fog.edit_area(board, payload)
            case "fog_reset":
                changed = board.fog_mask is not None
                board.fog_mask = None
            case "add_token":
                add_token(db, board, payload["kind"], payload["subjectId"])
            case "remove_token":
                db.delete(get_token(db, board, uuid_value(payload["tokenId"])))
            case "save_attack_profile" | "remove_attack_profile":
                token = get_token(db, board, uuid_value(payload["tokenId"]))
                if action == "save_attack_profile":
                    map_combat.save_profile(db, token, payload)
                else:
                    map_combat.remove_profile(db, token, payload)
                related = MapToken.character_id == token.character_id if token.character_id else MapToken.monster_id == token.monster_id
            case "attack" | "set_token_hp":
                encounter = encounters.get_encounter(db, campaign_id, board.encounter_id, lock=True) if board.encounter_id else None
                token = get_token(db, board, uuid_value(payload["tokenId"]))
                if action == "attack":
                    target = get_token(db, board, uuid_value(payload["targetId"]))
                    result = map_combat.resolve_attack(db, board, actor, role, token, target, encounter, payload, operation_id)
                else:
                    target = token
                    map_combat.set_token_hp(db, target, encounter, payload["current"])
                if target.character_id:
                    related = MapToken.character_id == target.character_id
                elif target.participant_id:
                    related = MapToken.participant_id == target.participant_id
                if result and result.get("spellSlot"):
                    caster = MapToken.character_id == token.character_id
                    related = or_(related, caster) if related is not None else caster
    if changed:
        board.revision += 1
        if action in ("fog_settings", "fog_area", "fog_reset"):
            board.fog_revision += 1
    db.add(MapOperation(map_id=map_id, actor_id=actor.id, operation_id=operation_id, inputs=inputs, result=result))
    db.flush()
    affected = [(map_id, was_published or board.published)] if changed else []
    if related is not None:
        affected.extend(entry for entry in maps_with_tokens(db, campaign_id, related) if entry[0] != map_id)
    if changed_encounter is not None:
        affected.extend(entry for entry in maps_for_encounter(db, campaign_id, changed_encounter) if entry not in affected)
    view = {"attack": map_combat.attack_view(result, dm=role == Role.DM)} if result else {}
    return {**map_view(db, board, actor, role), **view}, affected

import re
from collections import Counter
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .encounters import snapshot_monster
from .legacy_snapshot import pg_text
from .models import Encounter, ImportRun, LegacyRow, Monster, MonsterAction, Participant
from .rules import ABILITIES, ability_modifier

HP_DICE = re.compile(r"(\d{1,3})[dD](\d{1,3})\s*(?:([+-])\s*(\d{1,4}))?")


def legacy_hp(value) -> tuple[int | None, str | None]:
    if type(value) is int:
        return (value, None) if 1 <= value <= 9999 else (None, None)
    if not isinstance(value, str):
        return None, None
    pattern = value.strip()
    if re.fullmatch(r"[0-9]{1,4}", pattern):
        return (int(pattern) or None), None
    match = HP_DICE.fullmatch(pattern)
    if match is None:
        return None, None
    quantity, sides = int(match[1]), int(match[2])
    modifier = int(match[4] or "0") * (-1 if match[3] == "-" else 1)
    total = quantity * (sides + 1) // 2 + modifier
    return (total, pattern) if quantity and sides >= 2 and 1 <= total <= 9999 else (None, None)


def clean_text(value, maximum: int) -> str | None:
    if isinstance(value, str) and pg_text(value) and 1 <= len(value.strip()) <= maximum:
        return value.strip()
    return None


def numeric(value, minimum: int, maximum: int) -> bool:
    return type(value) is int and minimum <= value <= maximum


def activate_monsters(db: Session, campaign_id: UUID, rows: list[LegacyRow], report: Counter) -> dict[int, Monster]:
    existing = {monster.legacy_ordinal: monster for monster in db.scalars(select(Monster).where(
        Monster.campaign_id == campaign_id, Monster.legacy_ordinal.is_not(None),
    ))}
    monsters, new_monsters = {}, {}
    source_keys = Counter(row.payload.get("enemy_id") for row in rows
                          if row.source_table == "enemies" and type(row.payload.get("enemy_id")) is int)
    for row in (item for item in rows if item.source_table == "enemies"):
        data = row.payload
        key = data.get("enemy_id")
        if type(key) is not int or source_keys[key] != 1:
            report["skippedMonsters"] += 1
            continue
        if row.ordinal in existing:
            monsters[key] = existing[row.ordinal]
            continue
        hp, formula = legacy_hp(data.get("hp"))
        name = clean_text(data.get("name"), 120)
        ac, dex, speed, xp = (data.get(field) for field in ("ac", "att_dexterity", "speed", "xp"))
        if not (hp and name and numeric(ac, 0, 100) and numeric(dex, 0, 40)
                and numeric(speed, 0, 9999) and numeric(xp, 0, 2_147_483_647)):
            report["skippedMonsters"] += 1
            continue
        notes = [
            f"{label}\n{info}" for field, label in (
                ("info_ability", "Fähigkeiten"), ("info_dam_imm", "Schadensimmunitäten"),
                ("info_con_imm", "Zustandsimmunitäten"), ("info_senses", "Sinne"), ("info_languages", "Sprachen"),
            ) if (info := clean_text(data.get(field), 20000))
        ]
        monster = db.scalar(insert(Monster).values(
            id=uuid4(), campaign_id=campaign_id, legacy_ordinal=row.ordinal, name=name,
            hp_max=hp, hp_formula=formula, armor_class=ac, dexterity=dex or None, speed=speed, experience=xp,
            ability_scores={ability: score for ability in ABILITIES if ability != "dexterity"
                            and numeric(score := data.get(f"att_{ability}"), 1, 40)},
            notes="\n\n".join(notes) or None,
        ).returning(Monster))
        monsters[key] = new_monsters[key] = monster
        report["monstersAdded"] += 1
        if dex == 0:
            report["monstersMissingDexterity"] += 1
    for row in (item for item in rows if item.source_table == "enemy_attacks"):
        data = row.payload
        key = data.get("enemy_id")
        if type(key) is not int or key not in monsters:
            report["skippedActions"] += 1
            continue
        if key not in new_monsters:
            continue
        name = clean_text(data.get("attack_name"), 200)
        if not name:
            report["skippedActions"] += 1
            continue
        db.execute(insert(MonsterAction).values(
            monster_id=new_monsters[key].id, position=row.ordinal, name=name,
            description=clean_text(data.get("attack_description"), 20000),
        ))
        report["actionsAdded"] += 1
    return monsters


def activate_encounters(db: Session, campaign_id: UUID, rows: list[LegacyRow], monsters: dict, report: Counter) -> None:
    existing = set(db.scalars(select(Encounter.legacy_ordinal).where(
        Encounter.campaign_id == campaign_id, Encounter.legacy_ordinal.is_not(None),
    )))
    maps = {}
    new_encounters = {}
    for row in (item for item in rows if item.source_table == "maps"):
        key = row.payload.get("map_id")
        if type(key) not in (int, str):
            continue
        maps[key] = row.ordinal
        if row.ordinal in existing:
            continue
        name = clean_text(row.payload.get("map_name"), 120) or clean_text(row.payload.get("image_name"), 120)
        if not name:
            continue
        encounter_id = uuid4()
        db.execute(insert(Encounter).values(id=encounter_id, campaign_id=campaign_id,
                                            name=name, legacy_ordinal=row.ordinal))
        report["encountersAdded"] += 1
        new_encounters[key] = encounter_id
    snapshots = {}
    for row in (item for item in rows if item.source_table == "map_enemies"):
        data = row.payload
        map_key, monster_key = data.get("map_id"), data.get("creature_id")
        monster = monsters.get(monster_key) if type(monster_key) is int else None
        if type(map_key) not in (int, str) or map_key not in maps or monster is None:
            report["skippedParticipants"] += 1
            continue
        if map_key not in new_encounters:
            if maps[map_key] not in existing:
                report["skippedParticipants"] += 1
            continue
        if monster.id not in snapshots:
            snapshots[monster.id] = snapshot_monster(db, monster)
        hp = data.get("hp")
        if not numeric(hp, 1, 9999):
            hp = monster.hp_max
        db.execute(insert(Participant).values(
            campaign_id=campaign_id, encounter_id=new_encounters[map_key], monster_id=monster.id,
            label=clean_text(data.get("ind_name"), 200) or monster.name, sequence=row.ordinal,
            hp_current=hp, hp_max=hp,
            initiative_bonus=ability_modifier(monster.dexterity) if monster.dexterity is not None else None,
            legacy_ordinal=row.ordinal, monster_snapshot=snapshots[monster.id],
        ))
        report["participantsAdded"] += 1


def backfill_dm(db: Session, campaign_id: UUID, run_id: UUID) -> dict:
    if db.scalar(select(ImportRun.id).where(ImportRun.id == run_id, ImportRun.campaign_id == campaign_id)) is None:
        raise ValueError("The import run does not belong to this campaign.")
    rows = db.scalars(select(LegacyRow).where(LegacyRow.run_id == run_id, LegacyRow.source_table.in_(
        ("enemies", "enemy_attacks", "maps", "map_enemies"),
    )).order_by(LegacyRow.ordinal)).all()
    report = Counter(monstersAdded=0, monstersMissingDexterity=0, actionsAdded=0, encountersAdded=0, participantsAdded=0,
                     skippedMonsters=0, skippedActions=0, skippedParticipants=0)
    monsters = activate_monsters(db, campaign_id, rows, report)
    activate_encounters(db, campaign_id, rows, monsters, report)
    return dict(report)

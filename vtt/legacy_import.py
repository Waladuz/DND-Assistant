from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from .journal import backfill_journal
from .legacy_encounters import backfill_dm
from .legacy_portraits import activate_staged_portraits
from .legacy_snapshot import ImportFailure, Snapshot, SourceRow, encode_cell, legacy_media_path, pg_text
from .models import (
    Campaign, Character, CharacterItem, CharacterSpell, CharacterStat, ImportIssue, ImportRun,
    ItemDefinition, LegacyRow, SlotOverride, SpellDefinition,
)
from .rules import hp_in_range
from .rulebooks import LEGACY

MAPPING_VERSION = 1
ABILITIES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
SKILLS = {
    "acrobatics": "acrobatics", "animal_handling": "animal", "arcana": "arcana", "athletics": "athletics",
    "deception": "deception", "history": "history", "insight": "insight", "intimidation": "intimidation",
    "investigation": "investigation", "medicine": "medicine", "nature": "nature", "perception": "perception",
    "performance": "performance", "persuasion": "persuasion", "religion": "religion",
    "sleight_of_hand": "sleight", "stealth": "stealth", "survival": "survival",
}
ITEM_CATEGORIES = {"armor", "weapon", "replenishable", "tool"}
WEAPON_COMBAT_FIELDS = {
    "damage": "wep_dam_dice", "mode": "wep_type", "finesse": "wep_prop_finesse",
    "reach": "wep_prop_reach", "range": "wep_range_min", "thrown": "wep_range_thrown",
}
SPELL_COMBAT_FIELDS = {"attack": "Attack", "effect": "Damage/Effect"}
COIN_RATES = {188: 1, 189: 10, 190: 100}
SLOT_FIELDS = tuple(f"level_{level}" for level in range(1, 10))
REQUIRED_FIELDS = {
    "character": {"id", "base_name", "hp_current", "hp_max"},
    "items": {"id", "name", "type"},
    "spells": {"id", "Name", "Level"},
    "inventory": {"characterId", "itemId", "amount"},
    "equipment": {"player_id", "item_id"},
    "character_spells": {"character_id", "magic_id"},
    "mp_overrides": {"character_id", *SLOT_FIELDS},
}


@dataclass
class Plan:
    snapshot: Snapshot
    entities: dict = field(default_factory=dict)

    def map_row(self, row: SourceRow, model, **values) -> UUID:
        target = values.get("character_id") if model is SlotOverride else values["id"]
        row.target = target
        self.add(model, **values)
        return target

    def add(self, model, **values) -> None:
        self.entities.setdefault(model, []).append(values)

    def report(self) -> dict:
        return {
            "mappingVersion": MAPPING_VERSION,
            "sourceSha256": self.snapshot.sha256,
            "rows": sum(map(len, self.snapshot.tables.values())),
            "tables": {
                name: dict(sorted(Counter(row.disposition for row in rows).items()))
                for name, rows in sorted(self.snapshot.tables.items())
            },
            "issues": dict(sorted(Counter(
                f"{severity}:{code}" for rows in self.snapshot.tables.values()
                for row in rows for code, severity in row.issues.items()
            ).items())),
        }


def int32(value) -> bool:
    return type(value) is int and -(2 ** 31) <= value < 2 ** 31


def optional_integer(row: SourceRow, column: str) -> int | None:
    value = row.values.get(column)
    if value is not None and not int32(value):
        row.issues["unparsed_numeric_value"] = "warning"
        return None
    return value


def readable_text(row: SourceRow, column: str) -> str | None:
    value = row.values.get(column)
    if value is None:
        return None
    if not isinstance(value, str) or not pg_text(value):
        row.issues["unparsed_text_value"] = "warning"
        return None
    return value


def check_schema(snapshot: Snapshot) -> None:
    for table, fields in REQUIRED_FIELDS.items():
        if table == "mp_overrides" and table not in snapshot.tables:
            continue
        columns = {column[1] for column in snapshot.manifest["tables"].get(table, {}).get("columns", [])}
        if not fields <= columns:
            raise ImportFailure(f"Die Legacy-Tabelle {table} fehlt oder hat nicht die erwarteten Spalten.")


def unique_source_ids(rows: list[SourceRow], column: str):
    counts = Counter(row.values[column] for row in rows)
    for row in rows:
        key = row.values[column]
        if type(key) is not int or counts[key] != 1:
            row.issues["invalid_or_duplicate_source_id"] = "error"
        else:
            yield key, row


def map_characters(plan: Plan, campaign_id: UUID) -> dict[int, UUID]:
    result = {}
    for key, row in unique_source_ids(plan.snapshot.tables["character"], "id"):
        name = readable_text(row, "base_name")
        hp, maximum = row.values["hp_current"], row.values["hp_max"]
        if not name or not name.strip():
            row.issues["invalid_character_name"] = "error"
        if not (int32(hp) and int32(maximum) and hp_in_range(hp, maximum)):
            row.issues["invalid_character_hp"] = "error"
        if "error" in row.issues.values():
            continue
        level = optional_integer(row, "base_lvl")
        if level is not None and not 1 <= level <= 20:
            row.issues["invalid_character_level"] = "warning"
            level = None
        target = plan.map_row(
            row, Character, id=uuid4(), campaign_id=campaign_id, name=name,
            class_name=readable_text(row, "base_class"), species=readable_text(row, "base_race"),
            background=readable_text(row, "base_background"), level=level,
            experience=optional_integer(row, "base_exp"), base_ac=optional_integer(row, "base_ac"),
            initiative=optional_integer(row, "base_initiative"), speed=optional_integer(row, "base_speed"),
            hp_current=hp, hp_max=maximum, revision=0,
        )
        result[key] = target
        for kind, prefix, mapping in (
            ("ability", "att_", {ability: ability for ability in ABILITIES}),
            ("skill", "sk_", SKILLS),
            ("save", "st_", {ability: ability for ability in ABILITIES}),
        ):
            for code, suffix in mapping.items():
                score = optional_integer(row, prefix + suffix)
                if score is not None:
                    plan.add(CharacterStat, character_id=target, kind=kind, code=code, value=score)
    return result


def combat_data(row: SourceRow, fields: dict[str, str]) -> dict:
    return {name: encode_cell(row.values[column]) for name, column in fields.items() if row.values.get(column) is not None}


def map_item_definitions(plan: Plan, campaign_id: UUID) -> dict[int, tuple[UUID, str]]:
    result = {}
    item_rows = plan.snapshot.tables["items"]
    names = Counter(
        name.strip().casefold() for row in item_rows if (name := readable_text(row, "name")) and name.strip()
    )
    for key, row in unique_source_ids(item_rows, "id"):
        name = readable_text(row, "name")
        if not name or not name.strip():
            row.issues["invalid_item_name"] = "error"
            continue
        kind = readable_text(row, "type") or ""
        category = kind.strip().lower()
        if category not in ITEM_CATEGORIES:
            row.issues["unknown_item_category"] = "warning"
            category = "other"
        if names[name.strip().casefold()] > 1:
            row.issues["shared_item_name"] = "warning"
        for column, code in (("baseValue", "unparsed_item_value"), ("weight", "unparsed_item_weight")):
            value = row.values.get(column)
            if value is not None and not isinstance(value, (int, float)):
                row.issues[code] = "warning"
        target = plan.map_row(row, ItemDefinition, id=uuid4(), campaign_id=campaign_id, name=name, category=category,
                              combat_data=combat_data(row, WEAPON_COMBAT_FIELDS) if category == "weapon" else None)
        result[key] = (target, category)
    return result


def map_spell_definitions(plan: Plan, campaign_id: UUID) -> dict[int, UUID]:
    result = {}
    for key, row in unique_source_ids(plan.snapshot.tables["spells"], "id"):
        name = readable_text(row, "Name")
        level = row.values["Level"]
        if not name or not name.strip() or not (int32(level) and 0 <= level <= 9):
            row.issues["invalid_spell_definition"] = "error"
            continue
        result[key] = plan.map_row(
            row, SpellDefinition, id=uuid4(), campaign_id=campaign_id, name=name, level=level,
            school=readable_text(row, "School"), casting_time=readable_text(row, "Casting Time"),
            range_text=readable_text(row, "Range"), duration=readable_text(row, "Duration"),
            description=readable_text(row, "Details"),
            combat_data=combat_data(row, SPELL_COMBAT_FIELDS),
        )
    return result


def map_item_links(plan: Plan, campaign_id: UUID, characters: dict, items: dict) -> None:
    for table, owner_key, item_key in (("inventory", "characterId", "itemId"), ("equipment", "player_id", "item_id")):
        equipped = table == "equipment"
        pairs = set()
        for row in plan.snapshot.tables[table]:
            char = characters.get(row.values[owner_key])
            item = items.get(row.values[item_key])
            quantity = 1 if equipped else row.values["amount"]
            if char is None or item is None:
                row.issues["missing_active_item_reference"] = "error"
                continue
            item_id, category = item
            if not int32(quantity) or quantity <= 0 or (equipped and category not in {"weapon", "armor"}):
                row.issues["invalid_item_assignment"] = "error"
                continue
            if (char, item_id) in pairs:
                row.issues["duplicate_item_assignment"] = "error"
                continue
            pairs.add((char, item_id))
            if not equipped and row.values.get("isEquipped") is not None:
                row.issues["inventory_equipped_flag_ignored"] = "warning"
            plan.map_row(
                row, CharacterItem, id=uuid4(), campaign_id=campaign_id, character_id=char,
                item_id=item_id, quantity=quantity, equipped=equipped,
            )


def map_magic_links(plan: Plan, campaign_id: UUID, characters: dict, spells: dict) -> None:
    pairs = set()
    for row in plan.snapshot.tables["character_spells"]:
        char = characters.get(row.values["character_id"])
        spell = spells.get(row.values["magic_id"])
        if char is None or spell is None:
            row.issues["missing_active_spell_reference"] = "error"
        elif (char, spell) in pairs:
            row.issues["duplicate_character_spell"] = "error"
        else:
            pairs.add((char, spell))
            plan.map_row(row, CharacterSpell, id=uuid4(), campaign_id=campaign_id, character_id=char, spell_id=spell)
    for key, row in unique_source_ids(plan.snapshot.tables.get("mp_overrides", []), "character_id"):
        char = characters.get(key)
        limits = [row.values[column] for column in SLOT_FIELDS]
        if char is None or not all(int32(limit) and limit >= 0 for limit in limits):
            row.issues["invalid_slot_override"] = "error"
        else:
            plan.map_row(row, SlotOverride, character_id=char, limits=limits)


def flag_source_issues(snapshot: Snapshot, media_root: Path | None) -> None:
    tables = snapshot.tables
    for table, field_name, parent, parent_key, code in (
        ("enemy_attacks", "enemy_id", "enemies", "enemy_id", "missing_attack_enemy"),
        ("map_enemies", "map_id", "maps", "map_id", "missing_encounter_map"),
        ("map_enemies", "creature_id", "enemies", "enemy_id", "missing_encounter_enemy"),
        ("map_loot", "map_id", "maps", "map_id", "missing_loot_map"),
        ("map_loot", "item_id", "items", "id", "missing_loot_item"),
        ("journalItems", "journalTopicID", "journalTopics", "ID", "missing_journal_topic"),
        ("journalItems", "CharaID", "character", "id", "missing_journal_author"),
    ):
        parent_keys = {row.values.get(parent_key) for row in tables.get(parent, [])}
        for row in tables.get(table, []):
            child_key = row.values.get(field_name)
            if child_key is None and field_name == "CharaID":
                continue
            if child_key is None or child_key not in parent_keys:
                row.issues[code] = "error"
    for row in tables.get("maps", []):
        key = row.values.get("map_id")
        if type(key) is not int:
            row.issues["non_integer_map_id"] = "warning"
    money = Counter()
    for row in tables["inventory"]:
        values = row.values
        if values["itemId"] in COIN_RATES and type(values["amount"]) is int:
            money[values["characterId"]] += values["amount"] * COIN_RATES[values["itemId"]]
    for row in tables["character"]:
        if "money" in row.values and row.values["money"] != money[row.values["id"]]:
            row.issues["money_sources_disagree"] = "warning"
    if media_root is not None:
        root = media_root.resolve(strict=True)
        for table, column, directory, extension in (
            ("character", "portrait_id", "images", ".png"),
            ("enemies", "portrait_id", "enemy", ""),
            ("maps", "image_name", "maps", ""),
        ):
            for row in tables.get(table, []):
                if legacy_media_path(root, directory, row.values.get(column), extension) is None:
                    row.issues["missing_media_reference"] = "warning"


def plan_import(snapshot: Snapshot, campaign_id: UUID, media_root: Path | None = None) -> Plan:
    check_schema(snapshot)
    flag_source_issues(snapshot, media_root)
    plan = Plan(snapshot)
    characters = map_characters(plan, campaign_id)
    items = map_item_definitions(plan, campaign_id)
    spells = map_spell_definitions(plan, campaign_id)
    map_item_links(plan, campaign_id, characters, items)
    map_magic_links(plan, campaign_id, characters, spells)
    return plan


def activate_import(db: Session, snapshot: Snapshot, slug: str, media_root: Path | None = None) -> dict:
    campaign = db.scalar(select(Campaign).where(Campaign.slug == slug).with_for_update())
    if campaign is None:
        raise ImportFailure("Die Zielkampagne muss zuerst lokal angelegt werden.")
    prior = db.scalar(select(ImportRun).where(ImportRun.campaign_id == campaign.id))
    if prior is not None:
        if prior.source_sha256 == snapshot.sha256 and prior.mapping_version == MAPPING_VERSION:
            return {**prior.report, "runId": str(prior.id), "status": "already_imported"}
        raise ImportFailure("Diese Kampagne hat bereits einen Import. Wähle eine separate TEST-Kampagne.")
    if campaign.ruleset_code != LEGACY:
        raise ImportFailure("Der SQLite-Snapshot braucht eine Zielkampagne mit dem Regelpaket Legacy.")
    plan = plan_import(snapshot, campaign.id, media_root)
    report = plan.report()
    run_id = uuid4()
    db.execute(insert(ImportRun).values(
        id=run_id, campaign_id=campaign.id, source_sha256=snapshot.sha256,
        mapping_version=MAPPING_VERSION, manifest=snapshot.manifest, report=report,
    ))
    for model, records in plan.entities.items():
        db.execute(insert(model), records)
    for name, rows in snapshot.tables.items():
        if not rows:
            continue
        db.execute(insert(LegacyRow), [
            {"run_id": run_id, "source_table": name, "ordinal": row.ordinal, "source_rowid": row.rowid,
             "payload": {column: encode_cell(value) for column, value in row.values.items()},
             "disposition": row.disposition, "target_id": row.target}
            for row in rows
        ])
        issues = [
            {"run_id": run_id, "source_table": name, "ordinal": row.ordinal, "code": code, "severity": severity}
            for row in rows for code, severity in row.issues.items()
        ]
        if issues:
            db.execute(insert(ImportIssue), issues)
    journals = backfill_journal(db, campaign.id, run_id)
    dm_data = backfill_dm(db, campaign.id, run_id)
    result = {**report, "runId": str(run_id), "status": "imported", "journal": journals, "dm": dm_data}
    if media_root is not None:
        result["portraits"] = activate_staged_portraits(db, campaign.id, run_id, media_root)
    return result

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .campaigns import campaign_view, require_membership, require_ruleset
from .catalog import CATALOG_MODELS, catalog_scope, catalog_view
from .character_options import class_selection, class_skills, optional_name, options_view
from .combat_options import monster_base_saves
from .errors import VttError, invalid, not_found
from .identity import validated_label
from .legacy_snapshot import pg_text
from .models import Campaign, Character, CharacterStat, Encounter, Membership, Monster, MonsterAction, Role, SpellDefinition, User
from .play import INTEGER_MAX, INTEGER_MIN, integer
from .rulebooks import LEGACY
from .rules import ABILITIES, ability_modifier
from .spell_rules import default_rule, validate_override

ITEM_CATEGORIES = ("weapon", "armor", "tool", "replenishable", "other")


def revision_check(row, expected: int) -> None:
    if row.revision != expected:
        raise VttError(409, "revision_conflict", "Dieser Stand wurde inzwischen geändert. Lade die aktuellen Daten.")


def text_field(value, maximum: int, label: str) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str) or len(value) > maximum or not pg_text(value):
        raise invalid(f"{label} darf höchstens {maximum} Zeichen enthalten.")
    return value.strip() or None


def create_campaign(db: Session, actor: User, campaign_id: UUID, name, ruleset_code=LEGACY) -> dict:
    if not actor.is_admin:
        raise VttError(403, "forbidden", "Neue Kampagnen kann das Betriebskonto anlegen.")
    name = validated_label(name, "Der Kampagnenname", 100)
    require_ruleset(ruleset_code)
    campaign = db.scalar(insert(Campaign).values(
        id=campaign_id, slug=f"web-{campaign_id.hex}", name=name, ruleset_code=ruleset_code,
    ).on_conflict_do_nothing(index_elements=[Campaign.id]).returning(Campaign))
    if campaign is None:
        require_membership(db, campaign_id, actor.id, dm=True)
        campaign = db.get(Campaign, campaign_id)
        if (campaign.name, campaign.ruleset_code) != (name, ruleset_code):
            raise VttError(409, "operation_conflict", "Die Kampagne wurde bereits mit anderen Werten angelegt.")
    else:
        db.add(Membership(campaign_id=campaign.id, user_id=actor.id, role=Role.DM))
    return campaign_view(campaign, Role.DM)


def rename_campaign(db: Session, campaign_id: UUID, actor: User, name, revision: int) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    campaign = db.get(Campaign, campaign_id, with_for_update=True)
    revision_check(campaign, revision)
    campaign.name = validated_label(name, "Der Kampagnenname", 100)
    campaign.revision += 1
    return {**campaign_view(campaign, Role.DM), "revision": campaign.revision}


def encounter_summary(encounter: Encounter) -> dict:
    return {
        "id": str(encounter.id), "name": encounter.name, "status": encounter.status,
        "round": encounter.round_number, "imported": encounter.legacy_ordinal is not None,
    }


def dashboard(db: Session, campaign_id: UUID, actor: User) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True)
    campaign = db.get(Campaign, campaign_id)
    encounters = db.scalars(select(Encounter).where(Encounter.campaign_id == campaign_id)
                            .order_by(Encounter.created_at.desc(), Encounter.id)).all()
    characters = db.scalars(select(Character).where(Character.campaign_id == campaign_id)
                            .order_by(Character.name, Character.id)).all()
    return {
        "campaign": {**campaign_view(campaign, Role.DM), "revision": campaign.revision},
        **options_view(campaign.ruleset_code),
        "characters": [
            {"id": str(char.id), "kind": char.kind, "name": char.name, "level": char.level,
             "className": char.class_name, "active": char.active}
            for char in characters
        ],
        "encounters": [encounter_summary(item) for item in encounters],
    }


def create_character(db: Session, campaign_id: UUID, actor: User, character_id: UUID, data: dict) -> UUID:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    kind = data["kind"]
    if kind not in ("pc", "npc"):
        raise invalid("Wähle einen Spielercharakter oder einen NSC.")
    name = validated_label(data["name"], "Der Charaktername", 120)
    hp = integer(data["hpMax"], 1, 9999, "Trefferpunkte")
    level = integer(data["level"], 1, 20, "Stufe")
    campaign = db.get(Campaign, campaign_id, with_for_update={"read": True})
    class_name, subclass = class_selection(campaign.ruleset_code, kind, level, data["className"], data.get("subclassCode"))
    abilities = data["abilities"]
    if not isinstance(abilities, dict) or set(abilities) != set(ABILITIES):
        raise invalid("Gib Werte für die sechs Attribute ein.")
    scores = {key: integer(value, 1, 40, "Attribut") for key, value in abilities.items()}
    initiative = data.get("initiative")
    speed = data.get("speed")
    experience = data.get("experience")
    values = {
        "campaign_id": campaign_id, "name": name, "kind": kind, "hp_max": hp,
        "class_name": class_name, "subclass_code": subclass,
        "class_skills": class_skills(campaign.ruleset_code, class_name, data.get("classSkills", [])),
        "species": optional_name(data["species"], "Die Spezies"), "level": level,
        "base_ac": integer(data["armorClass"], 0, 100, "Rüstungsklasse"),
        "initiative": ability_modifier(scores["dexterity"]) if initiative is None
        else integer(initiative, INTEGER_MIN, INTEGER_MAX, "Initiative"),
        "speed": None if speed is None else integer(speed, 0, 9999, "Bewegungsrate"),
        "experience": None if experience is None else integer(experience, 0, INTEGER_MAX, "Erfahrung"),
    }
    inserted = db.scalar(insert(Character).values(id=character_id, hp_current=hp, **values)
                         .on_conflict_do_nothing(index_elements=[Character.id]).returning(Character.id))
    if inserted is None:
        prior = db.scalar(select(Character).where(Character.id == character_id, Character.campaign_id == campaign_id))
        if prior is None or any(getattr(prior, key) != value for key, value in values.items()):
            raise VttError(409, "operation_conflict", "Der Charakter wurde bereits mit anderen Werten angelegt.")
        stored_scores = dict(db.execute(select(CharacterStat.code, CharacterStat.value).where(
            CharacterStat.character_id == character_id, CharacterStat.kind == "ability",
        )).tuples().all())
        if stored_scores != scores:
            raise VttError(409, "operation_conflict", "Der Charakter wurde bereits mit anderen Attributen angelegt.")
    else:
        db.execute(insert(CharacterStat), [
            {"character_id": character_id, "kind": "ability", "code": key, "value": score}
            for key, score in scores.items()
        ])
    return character_id


def action_views(db: Session, monster_id: UUID) -> list[dict]:
    return [
        {"name": action.name, "description": action.description}
        for action in db.scalars(select(MonsterAction).where(MonsterAction.monster_id == monster_id)
                                 .order_by(MonsterAction.position))
    ]


def monster_view(db: Session, monster: Monster) -> dict:
    return {
        "id": str(monster.id), "name": monster.name, "hpMax": monster.hp_max, "armorClass": monster.armor_class,
        "dexterity": monster.dexterity, "speed": monster.speed, "experience": monster.experience,
        "notes": monster.notes, "hpFormula": monster.hp_formula, "revision": monster.revision,
        "actions": action_views(db, monster.id),
        "baseSavingThrows": monster_base_saves(monster), "saveOverrides": monster.save_overrides,
    }


def library_view(db: Session, kind: str, record, campaign_id: UUID) -> dict:
    if kind == "monsters":
        return monster_view(db, record)
    view = catalog_view(record, campaign_id)
    if isinstance(record, SpellDefinition):
        ruleset = db.get(Campaign, campaign_id).ruleset_code
        preset = default_rule(record.name, record.level, ruleset)
        view["combatRule"] = (record.combat_data or {}).get("mapRule")
        view["combatPreset"] = preset.view() if preset else None
    return view


def library_list(db: Session, campaign_id: UUID, actor: User, kind: str, query: str) -> list[dict]:
    require_membership(db, campaign_id, actor.id, dm=True)
    model = Monster if kind == "monsters" else CATALOG_MODELS.get(kind)
    if model is None:
        raise not_found()
    if len(query) > 120 or (query and not query.isprintable()):
        raise invalid("Gib einen Suchtext mit maximal 120 Zeichen ein.")
    scope = model.campaign_id == campaign_id if kind == "monsters" else catalog_scope(model, campaign_id, prefer_local=True)
    statement = select(model.id, model.name, model.campaign_id).where(scope)
    if query:
        statement = statement.where(model.name.icontains(query, autoescape=True))
    return [{"id": str(row.id), "name": row.name, "fromSharedCatalog": row.campaign_id != campaign_id}
            for row in db.execute(statement.order_by(model.name, model.id))]


def get_library_record(db: Session, campaign_id: UUID, kind: str, record_id: UUID, *, lock: bool = False):
    model = Monster if kind == "monsters" else CATALOG_MODELS.get(kind)
    if model is None:
        raise not_found()
    statement = select(model).where(model.id == record_id, model.campaign_id == campaign_id)
    record = db.scalar(statement.with_for_update(read=not lock))
    if record is None:
        raise not_found()
    return record


def library_values(kind: str, data: dict) -> tuple[dict, list[dict]]:
    name = validated_label(data["name"], "Der Name", 120)
    if kind == "items":
        if data["category"] not in ITEM_CATEGORIES:
            raise invalid("Diese Gegenstandskategorie ist nicht verfügbar.")
        return {"name": name, "category": data["category"]}, []
    if kind == "spells":
        return {
            "name": name, "level": integer(data["level"], 0, 9, "Zaubergrad"),
            "school": text_field(data["school"], 100, "Schule"),
            "casting_time": text_field(data["castingTime"], 120, "Wirkzeit"),
            "range_text": text_field(data["range"], 120, "Reichweite"),
            "duration": text_field(data["duration"], 120, "Dauer"),
            "description": text_field(data["description"], 20000, "Beschreibung"),
        }, []
    actions = data["actions"]
    if not isinstance(actions, list) or len(actions) > 30 or any(
        not isinstance(action, dict) or action.keys() != {"name", "description"} for action in actions
    ):
        raise invalid("Ein Monster kann bis zu 30 Aktionen mit Name und Beschreibung haben.")
    values = {
        "name": name, "hp_max": integer(data["hpMax"], 1, 9999, "Trefferpunkte"),
        "armor_class": integer(data["armorClass"], 0, 100, "Rüstungsklasse"),
        "dexterity": None if data["dexterity"] is None else integer(data["dexterity"], 1, 40, "Geschicklichkeit"),
        "speed": integer(data["speed"], 0, 9999, "Bewegungsrate"),
        "experience": integer(data["experience"], 0, 2_147_483_647, "Erfahrung"),
        "notes": text_field(data["notes"], 20000, "Notizen"),
    }
    if "saveOverrides" in data:
        overrides = data["saveOverrides"]
        if not isinstance(overrides, dict) or not overrides.keys() <= set(ABILITIES):
            raise invalid("Verwende nur die sechs Attribute für Rettungswurfboni.")
        values["save_overrides"] = {ability: integer(bonus, -99, 99, "Rettungswurfbonus") for ability, bonus in overrides.items()}
    return values, [{"name": validated_label(action["name"], "Der Aktionsname", 200),
          "description": text_field(action["description"], 20000, "Aktionsbeschreibung")} for action in actions]


def save_library(db: Session, campaign_id: UUID, actor: User, kind: str, record_id: UUID, data: dict,
                 revision: int | None) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    values, actions = library_values(kind, data)
    model = Monster if kind == "monsters" else CATALOG_MODELS[kind]
    has_rule = kind == "spells" and "combatRule" in data
    if has_rule:
        rule = validate_override(data["combatRule"], values["level"])
    if revision is None:
        if has_rule:
            values["combat_data"] = {"mapRule": rule} if rule is not None else None
        record = db.scalar(insert(model).values(
            id=record_id, campaign_id=campaign_id, **values,
        ).on_conflict_do_nothing(index_elements=[model.id]).returning(model))
        if record is None:
            prior = get_library_record(db, campaign_id, kind, record_id)
            if any(getattr(prior, key) != value for key, value in values.items()) or (
                kind == "monsters" and action_views(db, record_id) != actions
            ):
                raise VttError(409, "operation_conflict", "Der Datensatz wurde bereits mit anderen Werten angelegt.")
            return library_view(db, kind, prior, campaign_id)
    else:
        record = get_library_record(db, campaign_id, kind, record_id, lock=True)
        revision_check(record, revision)
        if kind == "spells":
            metadata = dict(record.combat_data or {})
            if has_rule:
                if rule is None:
                    metadata.pop("mapRule", None)
                else:
                    metadata["mapRule"] = rule
                record.combat_data = metadata or None
            elif values["level"] != record.level:
                validate_override(metadata.get("mapRule"), values["level"])
        for key, value in values.items():
            setattr(record, key, value)
        record.revision += 1
        if kind == "monsters":
            db.execute(delete(MonsterAction).where(MonsterAction.monster_id == record_id))
    if actions:
        db.execute(insert(MonsterAction), [
            {"monster_id": record_id, "position": position, **action} for position, action in enumerate(actions, 1)
        ])
    return library_view(db, kind, record, campaign_id)

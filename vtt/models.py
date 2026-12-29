from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Integer, LargeBinary,
    String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class Role(StrEnum):
    DM = "DM"
    PLAYER = "PLAYER"
    SPECTATOR = "SPECTATOR"


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    username: Mapped[str] = mapped_column(String(32), unique=True)
    display_name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(Text)
    is_admin: Mapped[bool] = mapped_column(default=False, server_default="false")


class BrowserSession(Base):
    __tablename__ = "browser_sessions"

    token_digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class AuthLimit(Base):
    __tablename__ = "auth_limits"
    __table_args__ = (CheckConstraint("attempts > 0", name="positive_attempts"),)

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    reset_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    attempts: Mapped[int]


class RulesetVersion(Base):
    __tablename__ = "ruleset_versions"
    __table_args__ = (UniqueConstraint("edition", "version"),)

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    edition: Mapped[str] = mapped_column(String(16))
    version: Mapped[str] = mapped_column(String(16))
    source_url: Mapped[str | None] = mapped_column(Text)
    license_code: Mapped[str | None] = mapped_column(String(32))


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    ruleset_code: Mapped[str] = mapped_column(ForeignKey("ruleset_versions.code"))
    revision: Mapped[int] = mapped_column(server_default="0")
    catalog_shared: Mapped[bool] = mapped_column(server_default="false")


class CampaignRulesetChange(Base):
    __tablename__ = "campaign_ruleset_changes"

    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"), primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    previous_code: Mapped[str] = mapped_column(ForeignKey("ruleset_versions.code"))
    ruleset_code: Mapped[str] = mapped_column(ForeignKey("ruleset_versions.code"))
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (CheckConstraint("role IN ('DM', 'PLAYER', 'SPECTATOR')", name="role"),)

    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(16))


class Invitation(Base):
    __tablename__ = "invitations"
    __table_args__ = (
        CheckConstraint("role IN ('PLAYER', 'SPECTATOR')", name="role"),
        CheckConstraint("(redeemed_at IS NULL) = (redeemed_by IS NULL)", name="redemption"),
        CheckConstraint("revoked_at IS NULL OR redeemed_at IS NULL", name="final_state"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"), index=True)
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    role: Mapped[str] = mapped_column(String(16))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    redeemed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Character(Base):
    __tablename__ = "characters"
    __table_args__ = (
        UniqueConstraint("campaign_id", "id"),
        CheckConstraint("hp_max > 0 AND hp_current BETWEEN 0 AND hp_max", name="hp_range"),
        CheckConstraint("revision >= 0", name="revision"),
        CheckConstraint("level IS NULL OR level BETWEEN 1 AND 20", name="level"),
        CheckConstraint("kind IN ('pc', 'npc')", name="kind"),
        CheckConstraint("cardinality(class_skills) <= 4 AND array_position(class_skills, NULL) IS NULL", name="class_skills"),
        CheckConstraint("temp_hp >= 0 AND hit_dice_spent BETWEEN 0 AND COALESCE(level, 0)", name="resources"),
        CheckConstraint(
            "cardinality(spent_slots) = 9 AND array_position(spent_slots, NULL) IS NULL AND 0 <= ALL(spent_slots)",
            name="spent_slots",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"))
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(3), server_default="pc")
    active: Mapped[bool] = mapped_column(server_default="true")
    class_name: Mapped[str | None] = mapped_column(Text)
    class_skills: Mapped[list[str]] = mapped_column(ARRAY(String(28)), server_default="{}")
    subclass_code: Mapped[str | None] = mapped_column(String(32))
    species: Mapped[str | None] = mapped_column(Text)
    background: Mapped[str | None] = mapped_column(Text)
    level: Mapped[int | None]
    experience: Mapped[int | None]
    base_ac: Mapped[int | None]
    initiative: Mapped[int | None]
    speed: Mapped[int | None]
    hp_current: Mapped[int]
    hp_max: Mapped[int]
    revision: Mapped[int] = mapped_column(default=0, server_default="0")
    temp_hp: Mapped[int] = mapped_column(server_default="0")
    hit_dice_spent: Mapped[int] = mapped_column(server_default="0")
    spent_slots: Mapped[list[int]] = mapped_column(ARRAY(Integer), server_default="{0,0,0,0,0,0,0,0,0}")
    conditions: Mapped[list[str]] = mapped_column(ARRAY(String(24)), server_default="{}")


class CharacterAccess(Base):
    __tablename__ = "character_access"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id")),
        ForeignKeyConstraint(("campaign_id", "user_id"), ("memberships.campaign_id", "memberships.user_id")),
    )

    campaign_id: Mapped[UUID] = mapped_column(primary_key=True)
    character_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(primary_key=True, index=True)


class CharacterStat(Base):
    __tablename__ = "character_stats"
    __table_args__ = (CheckConstraint("kind IN ('ability', 'skill', 'save')", name="kind"),)

    character_id: Mapped[UUID] = mapped_column(ForeignKey("characters.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(12), primary_key=True)
    code: Mapped[str] = mapped_column(String(28), primary_key=True)
    value: Mapped[int]


class ItemDefinition(Base):
    __tablename__ = "item_definitions"
    __table_args__ = (
        UniqueConstraint("campaign_id", "id"),
        UniqueConstraint("campaign_id", "catalog_source_id", name="uq_item_definitions_campaign_catalog_source"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"))
    catalog_source_id: Mapped[UUID | None] = mapped_column(ForeignKey("item_definitions.id"))
    name: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(24))
    combat_data: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    revision: Mapped[int] = mapped_column(server_default="0")


class CharacterItem(Base):
    __tablename__ = "character_items"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id")),
        ForeignKeyConstraint(("campaign_id", "item_id"), ("item_definitions.campaign_id", "item_definitions.id"),
                             name="fk_character_items_campaign_item"),
        UniqueConstraint("character_id", "item_id", "equipped"),
        CheckConstraint("quantity > 0", name="positive_quantity"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID]
    character_id: Mapped[UUID]
    item_id: Mapped[UUID]
    quantity: Mapped[int]
    equipped: Mapped[bool]


class SpellDefinition(Base):
    __tablename__ = "spell_definitions"
    __table_args__ = (
        UniqueConstraint("campaign_id", "id"),
        UniqueConstraint("campaign_id", "catalog_source_id", name="uq_spell_definitions_campaign_catalog_source"),
        CheckConstraint("level BETWEEN 0 AND 9", name="level"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"))
    catalog_source_id: Mapped[UUID | None] = mapped_column(ForeignKey("spell_definitions.id"))
    name: Mapped[str] = mapped_column(Text)
    level: Mapped[int]
    school: Mapped[str | None] = mapped_column(Text)
    casting_time: Mapped[str | None] = mapped_column(Text)
    range_text: Mapped[str | None] = mapped_column(Text)
    duration: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    combat_data: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    revision: Mapped[int] = mapped_column(server_default="0")


class CharacterSpell(Base):
    __tablename__ = "character_spells"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id")),
        ForeignKeyConstraint(("campaign_id", "spell_id"), ("spell_definitions.campaign_id", "spell_definitions.id"),
                             name="fk_character_spells_campaign_spell"),
        UniqueConstraint("character_id", "spell_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID]
    character_id: Mapped[UUID]
    spell_id: Mapped[UUID]


class SlotOverride(Base):
    __tablename__ = "slot_overrides"
    __table_args__ = (
        CheckConstraint(
            "cardinality(limits) = 9 AND array_position(limits, NULL) IS NULL AND 0 <= ALL(limits)",
            name="nine_nonnegative_limits",
        ),
    )

    character_id: Mapped[UUID] = mapped_column(ForeignKey("characters.id"), primary_key=True)
    limits: Mapped[list[int]] = mapped_column(ARRAY(Integer))


class HpChange(Base):
    __tablename__ = "hp_changes"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id")),
        UniqueConstraint("character_id", "actor_id", "operation_id"),
        CheckConstraint("revision > 0", name="revision"),
        CheckConstraint(
            "hp_max > 0 AND previous_hp BETWEEN 0 AND hp_max AND current_hp BETWEEN 0 AND hp_max "
            "AND previous_hp <> current_hp",
            name="hp_range",
        ),
    )

    character_id: Mapped[UUID] = mapped_column(primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[UUID]
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    operation_id: Mapped[UUID]
    previous_hp: Mapped[int]
    current_hp: Mapped[int]
    hp_max: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CharacterEvent(Base):
    __tablename__ = "character_events"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id")),
        UniqueConstraint("character_id", "actor_id", "operation_id"),
        CheckConstraint("revision > 0", name="revision"),
    )

    character_id: Mapped[UUID] = mapped_column(primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[UUID]
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    operation_id: Mapped[UUID]
    action: Mapped[str] = mapped_column(String(32))
    inputs: Mapped[dict] = mapped_column(JSONB)
    result: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ItemRequest(Base):
    __tablename__ = "item_requests"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id")),
        ForeignKeyConstraint(("campaign_id", "item_id"), ("item_definitions.campaign_id", "item_definitions.id"),
                             name="fk_item_requests_campaign_item"),
        CheckConstraint("quantity BETWEEN 1 AND 999", name="quantity"),
        CheckConstraint("status IN ('pending', 'approved', 'denied')", name="status"),
        CheckConstraint(
            "(status = 'pending') = (decided_at IS NULL) AND (decided_at IS NULL) = (decided_by IS NULL)",
            name="decision",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(index=True)
    character_id: Mapped[UUID] = mapped_column(index=True)
    item_id: Mapped[UUID]
    quantity: Mapped[int]
    requested_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(12), server_default="pending")
    decided_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class JournalTopic(Base):
    __tablename__ = "journal_topics"
    __table_args__ = (
        UniqueConstraint("campaign_id", "id"),
        UniqueConstraint("campaign_id", "legacy_ordinal", name="uq_journal_topics_import"),
        CheckConstraint("visibility IN ('shared', 'dm')", name="visibility"),
        CheckConstraint("kind IN ('journal', 'session')", name="kind"),
        CheckConstraint("revision >= 0", name="revision"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"))
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(12))
    visibility: Mapped[str] = mapped_column(String(8))
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    legacy_ordinal: Mapped[int | None]
    revision: Mapped[int] = mapped_column(server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class JournalEntry(Base):
    __tablename__ = "journal_entries"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "topic_id"), ("journal_topics.campaign_id", "journal_topics.id")),
        ForeignKeyConstraint(("campaign_id", "author_character_id"), ("characters.campaign_id", "characters.id"),
                             name="fk_journal_entries_campaign_character"),
        UniqueConstraint("campaign_id", "legacy_ordinal"),
        CheckConstraint("length(btrim(body)) BETWEEN 1 AND 20000", name="body"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID]
    topic_id: Mapped[UUID] = mapped_column(index=True)
    body: Mapped[str] = mapped_column(Text)
    author_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    author_character_id: Mapped[UUID | None]
    legacy_ordinal: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ImportRun(Base):
    __tablename__ = "import_runs"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"), unique=True)
    source_sha256: Mapped[str] = mapped_column(String(64))
    mapping_version: Mapped[int]
    manifest: Mapped[dict] = mapped_column(JSONB)
    report: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LegacyRow(Base):
    __tablename__ = "legacy_rows"
    __table_args__ = (
        CheckConstraint("disposition IN ('active', 'staged', 'exception')", name="disposition"),
        CheckConstraint(
            "(disposition = 'active') = (target_id IS NOT NULL)",
            name="mapped_target",
        ),
    )

    run_id: Mapped[UUID] = mapped_column(ForeignKey("import_runs.id"), primary_key=True)
    source_table: Mapped[str] = mapped_column(Text, primary_key=True)
    ordinal: Mapped[int] = mapped_column(primary_key=True)
    source_rowid: Mapped[int | None] = mapped_column(BigInteger)
    payload: Mapped[dict] = mapped_column(JSONB)
    disposition: Mapped[str] = mapped_column(String(12))
    target_id: Mapped[UUID | None]


class ImportIssue(Base):
    __tablename__ = "import_issues"
    __table_args__ = (
        ForeignKeyConstraint(
            ("run_id", "source_table", "ordinal"),
            ("legacy_rows.run_id", "legacy_rows.source_table", "legacy_rows.ordinal"),
        ),
        CheckConstraint("severity IN ('warning', 'error')", name="severity"),
    )

    run_id: Mapped[UUID] = mapped_column(primary_key=True)
    source_table: Mapped[str] = mapped_column(Text, primary_key=True)
    ordinal: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(48), primary_key=True)
    severity: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(12), server_default="open")


class Monster(Base):
    __tablename__ = "monsters"
    __table_args__ = (
        UniqueConstraint("campaign_id", "id"),
        UniqueConstraint("campaign_id", "legacy_ordinal", name="uq_monsters_import"),
        CheckConstraint("hp_max BETWEEN 1 AND 9999 AND armor_class BETWEEN 0 AND 100", name="combat_stats"),
        CheckConstraint("(dexterity IS NULL OR dexterity BETWEEN 1 AND 40) AND speed BETWEEN 0 AND 9999 AND experience >= 0", name="stats"),
        CheckConstraint("jsonb_typeof(ability_scores) = 'object' AND jsonb_typeof(save_overrides) = 'object'", name="save_data"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"))
    name: Mapped[str] = mapped_column(String(120))
    hp_max: Mapped[int]
    armor_class: Mapped[int]
    dexterity: Mapped[int | None]
    ability_scores: Mapped[dict] = mapped_column(JSONB, server_default="{}")
    save_overrides: Mapped[dict] = mapped_column(JSONB, server_default="{}")
    speed: Mapped[int]
    experience: Mapped[int]
    notes: Mapped[str | None] = mapped_column(Text)
    hp_formula: Mapped[str | None] = mapped_column(Text)
    revision: Mapped[int] = mapped_column(server_default="0")
    legacy_ordinal: Mapped[int | None]


class MonsterAction(Base):
    __tablename__ = "monster_actions"
    __table_args__ = (
        CheckConstraint("position > 0", name="position"),
    )

    monster_id: Mapped[UUID] = mapped_column(ForeignKey("monsters.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)


class Encounter(Base):
    __tablename__ = "encounters"
    __table_args__ = (
        UniqueConstraint("campaign_id", "id"),
        UniqueConstraint("campaign_id", "legacy_ordinal", name="uq_encounters_import"),
        CheckConstraint("status IN ('draft', 'active', 'finished')", name="status"),
        CheckConstraint("revision >= 0 AND round_number >= 0 AND turn_index >= 0", name="position"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"))
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(10), server_default="draft")
    revision: Mapped[int] = mapped_column(server_default="0")
    round_number: Mapped[int] = mapped_column(server_default="0")
    turn_index: Mapped[int] = mapped_column(server_default="0")
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    legacy_ordinal: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Participant(Base):
    __tablename__ = "encounter_participants"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "encounter_id"), ("encounters.campaign_id", "encounters.id")),
        ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id"),
                             name="fk_encounter_participants_character"),
        ForeignKeyConstraint(("campaign_id", "monster_id"), ("monsters.campaign_id", "monsters.id"),
                             name="fk_encounter_participants_monster"),
        UniqueConstraint("encounter_id", "sequence", name="uq_encounter_participants_sequence"),
        UniqueConstraint("encounter_id", "character_id", name="uq_encounter_participants_character"),
        UniqueConstraint("encounter_id", "legacy_ordinal", name="uq_encounter_participants_import"),
        CheckConstraint("sequence > 0", name="sequence"),
        CheckConstraint(
            "(character_id IS NOT NULL AND monster_id IS NULL AND hp_current IS NULL AND hp_max IS NULL) OR "
            "(character_id IS NULL AND monster_id IS NOT NULL AND hp_max IS NOT NULL AND hp_current IS NOT NULL "
            "AND hp_max BETWEEN 1 AND 9999 AND hp_current BETWEEN 0 AND hp_max)",
            name="source_health",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID]
    encounter_id: Mapped[UUID]
    character_id: Mapped[UUID | None]
    monster_id: Mapped[UUID | None]
    label: Mapped[str] = mapped_column(Text)
    sequence: Mapped[int]
    initiative: Mapped[int | None]
    initiative_bonus: Mapped[int | None]
    hp_current: Mapped[int | None]
    hp_max: Mapped[int | None]
    monster_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    legacy_ordinal: Mapped[int | None]


class EncounterOperation(Base):
    __tablename__ = "encounter_operations"

    encounter_id: Mapped[UUID] = mapped_column(ForeignKey("encounters.id"), primary_key=True)
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    operation_id: Mapped[UUID] = mapped_column(primary_key=True)
    inputs: Mapped[dict] = mapped_column(JSONB)


class BattleMap(Base):
    __tablename__ = "battle_maps"
    __table_args__ = (
        UniqueConstraint("campaign_id", "id"),
        UniqueConstraint("campaign_id", "legacy_ordinal", name="uq_battle_maps_import"),
        ForeignKeyConstraint(("campaign_id", "encounter_id"), ("encounters.campaign_id", "encounters.id"),
                             name="fk_battle_maps_encounter"),
        CheckConstraint("width BETWEEN 1 AND 4096 AND height BETWEEN 1 AND 4096", name="dimensions"),
        CheckConstraint("cell_width BETWEEN 4 AND 512 AND cell_height BETWEEN 4 AND 512", name="grid"),
        CheckConstraint("origin_x BETWEEN 0 AND 511 AND origin_y BETWEEN 0 AND 511", name="origin"),
        CheckConstraint("revision >= 0", name="revision"),
        CheckConstraint("fog_revision >= 0", name="fog_revision"),
        CheckConstraint("fog_reveal_radius BETWEEN 0 AND 8", name="fog_reveal_radius"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(ForeignKey("campaigns.id"))
    encounter_id: Mapped[UUID | None]
    name: Mapped[str] = mapped_column(String(120))
    width: Mapped[int]
    height: Mapped[int]
    cell_width: Mapped[int]
    cell_height: Mapped[int]
    origin_x: Mapped[int] = mapped_column(server_default="0")
    origin_y: Mapped[int] = mapped_column(server_default="0")
    grid_visible: Mapped[bool] = mapped_column(server_default="true")
    snap: Mapped[bool] = mapped_column(server_default="true")
    published: Mapped[bool] = mapped_column(server_default="false")
    revision: Mapped[int] = mapped_column(server_default="0")
    fog_enabled: Mapped[bool] = mapped_column(server_default="false")
    fog_revision: Mapped[int] = mapped_column(server_default="0")
    fog_reveal_radius: Mapped[int] = mapped_column(server_default="2")
    fog_mask: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    legacy_ordinal: Mapped[int | None]
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))


class MapImage(Base):
    __tablename__ = "map_images"

    map_id: Mapped[UUID] = mapped_column(ForeignKey("battle_maps.id"), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)


class TokenPortrait(Base):
    __tablename__ = "token_portraits"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id"),
                             name="fk_token_portraits_character", ondelete="CASCADE"),
        ForeignKeyConstraint(("campaign_id", "monster_id"), ("monsters.campaign_id", "monsters.id"),
                             name="fk_token_portraits_monster", ondelete="CASCADE"),
        UniqueConstraint("campaign_id", "character_id", name="uq_token_portraits_character"),
        UniqueConstraint("campaign_id", "monster_id", name="uq_token_portraits_monster"),
        CheckConstraint("(character_id IS NULL) <> (monster_id IS NULL)", name="subject"),
        CheckConstraint("revision >= 0", name="revision"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID]
    character_id: Mapped[UUID | None]
    monster_id: Mapped[UUID | None]
    data: Mapped[bytes] = mapped_column(LargeBinary)
    revision: Mapped[int] = mapped_column(server_default="0")


class MapToken(Base):
    __tablename__ = "map_tokens"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "map_id"), ("battle_maps.campaign_id", "battle_maps.id")),
        ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id"),
                             name="fk_map_tokens_character"),
        ForeignKeyConstraint(("campaign_id", "monster_id"), ("monsters.campaign_id", "monsters.id"),
                             name="fk_map_tokens_monster"),
        UniqueConstraint("map_id", "participant_id", name="uq_map_tokens_participant"),
        CheckConstraint("(character_id IS NULL) <> (monster_id IS NULL)", name="subject"),
        CheckConstraint("x >= 0 AND y >= 0 AND revision >= 0", name="position"),
        CheckConstraint(
            "(monster_id IS NULL AND hp_current IS NULL AND hp_max IS NULL AND participant_id IS NULL) OR "
            "(monster_id IS NOT NULL AND hp_max IS NOT NULL AND hp_current IS NOT NULL "
            "AND hp_max BETWEEN 1 AND 9999 AND hp_current BETWEEN 0 AND hp_max)",
            name="monster_health",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID]
    map_id: Mapped[UUID] = mapped_column(index=True)
    character_id: Mapped[UUID | None]
    monster_id: Mapped[UUID | None]
    participant_id: Mapped[UUID | None] = mapped_column(ForeignKey("encounter_participants.id", ondelete="SET NULL"), index=True)
    hp_current: Mapped[int | None]
    hp_max: Mapped[int | None]
    name: Mapped[str] = mapped_column(Text)
    x: Mapped[int]
    y: Mapped[int]
    revision: Mapped[int] = mapped_column(server_default="0")


class MapOperation(Base):
    __tablename__ = "map_operations"

    map_id: Mapped[UUID] = mapped_column(ForeignKey("battle_maps.id"), primary_key=True)
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    operation_id: Mapped[UUID] = mapped_column(primary_key=True)
    inputs: Mapped[dict] = mapped_column(JSONB)
    result: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))


class AttackProfile(Base):
    __tablename__ = "attack_profiles"
    __table_args__ = (
        ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id"),
                             name="fk_attack_profiles_character", ondelete="CASCADE"),
        ForeignKeyConstraint(("campaign_id", "monster_id"), ("monsters.campaign_id", "monsters.id"),
                             name="fk_attack_profiles_monster", ondelete="CASCADE"),
        ForeignKeyConstraint(("campaign_id", "item_id"), ("item_definitions.campaign_id", "item_definitions.id"),
                             name="fk_attack_profiles_item"),
        ForeignKeyConstraint(("campaign_id", "spell_id"), ("spell_definitions.campaign_id", "spell_definitions.id"),
                             name="fk_attack_profiles_spell"),
        CheckConstraint("(character_id IS NULL) <> (monster_id IS NULL)", name="subject"),
        CheckConstraint("kind IN ('weapon', 'spell', 'ability')", name="kind"),
        CheckConstraint(
            "(item_id IS NULL OR (kind = 'weapon' AND character_id IS NOT NULL)) AND "
            "(spell_id IS NULL OR (kind = 'spell' AND character_id IS NOT NULL))",
            name="catalog_source",
        ),
        CheckConstraint("attack_bonus BETWEEN -99 AND 99 AND range_cells BETWEEN 1 AND 1024 AND revision >= 0",
                        name="values"),
        CheckConstraint(
            "(save_ability IS NULL AND save_dc IS NULL AND NOT half_on_success) OR "
            "(save_ability IS NOT NULL AND save_dc IS NOT NULL AND save_dc BETWEEN 1 AND 99 AND "
            "save_ability IN ('strength', 'dexterity', 'constitution', 'intelligence', 'wisdom', 'charisma'))",
            name="saving_throw",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    campaign_id: Mapped[UUID]
    character_id: Mapped[UUID | None] = mapped_column(index=True)
    monster_id: Mapped[UUID | None] = mapped_column(index=True)
    item_id: Mapped[UUID | None]
    spell_id: Mapped[UUID | None]
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(8))
    attack_bonus: Mapped[int]
    save_ability: Mapped[str | None] = mapped_column(String(16))
    save_dc: Mapped[int | None]
    half_on_success: Mapped[bool] = mapped_column(server_default="false")
    damage_expression: Mapped[str] = mapped_column(String(16))
    range_cells: Mapped[int]
    revision: Mapped[int] = mapped_column(server_default="0")

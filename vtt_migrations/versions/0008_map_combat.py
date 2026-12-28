"""Persist map combat profiles, individual monster health, and attack receipts.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("map_operations", sa.Column("result", postgresql.JSONB(), nullable=True))
    op.add_column("map_tokens", sa.Column("participant_id", sa.Uuid(), nullable=True))
    op.add_column("map_tokens", sa.Column("hp_current", sa.Integer(), nullable=True))
    op.add_column("map_tokens", sa.Column("hp_max", sa.Integer(), nullable=True))
    op.create_foreign_key(op.f("fk_map_tokens_participant_id_encounter_participants"),
                          "map_tokens", "encounter_participants", ["participant_id"], ["id"], ondelete="SET NULL")
    op.create_index(op.f("ix_map_tokens_participant_id"), "map_tokens", ["participant_id"])
    op.create_unique_constraint("uq_map_tokens_participant", "map_tokens", ["map_id", "participant_id"])
    # Preexisting boards had no participant IDs. Match only unique, identical source-and-label pairs within a board.
    op.execute("""
        WITH candidates AS (
            SELECT token.id AS token_id, participant.id AS participant_id, participant.hp_current, participant.hp_max,
                count(*) OVER (PARTITION BY token.id) AS participants_per_token,
                count(*) OVER (PARTITION BY token.map_id, participant.id) AS tokens_per_participant
            FROM map_tokens token
            JOIN battle_maps board ON board.id = token.map_id
            JOIN encounter_participants participant ON participant.encounter_id = board.encounter_id
                AND participant.campaign_id = token.campaign_id
                AND participant.monster_id = token.monster_id AND participant.label = token.name
        )
        UPDATE map_tokens token
        SET participant_id = match.participant_id, hp_current = match.hp_current, hp_max = match.hp_max
        FROM candidates match
        WHERE token.id = match.token_id AND match.participants_per_token = 1 AND match.tokens_per_participant = 1
    """)
    op.execute("""
        UPDATE map_tokens token SET hp_current = monster.hp_max, hp_max = monster.hp_max
        FROM monsters monster WHERE monster.id = token.monster_id AND token.participant_id IS NULL
    """)
    op.create_check_constraint(op.f("ck_map_tokens_monster_health"), "map_tokens",
                               "(monster_id IS NULL AND hp_current IS NULL AND hp_max IS NULL AND participant_id IS NULL) OR "
                               "(monster_id IS NOT NULL AND hp_max IS NOT NULL AND hp_current IS NOT NULL "
                               "AND hp_max BETWEEN 1 AND 9999 AND hp_current BETWEEN 0 AND hp_max)")
    op.create_table(
        "attack_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("character_id", sa.Uuid(), nullable=True),
        sa.Column("monster_id", sa.Uuid(), nullable=True),
        sa.Column("item_id", sa.Uuid(), nullable=True),
        sa.Column("spell_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("attack_bonus", sa.Integer(), nullable=False),
        sa.Column("damage_expression", sa.String(16), nullable=False),
        sa.Column("range_cells", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attack_profiles")),
        sa.ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id"),
                                name="fk_attack_profiles_character", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(("campaign_id", "monster_id"), ("monsters.campaign_id", "monsters.id"),
                                name="fk_attack_profiles_monster", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(("campaign_id", "item_id"), ("item_definitions.campaign_id", "item_definitions.id"),
                                name="fk_attack_profiles_item"),
        sa.ForeignKeyConstraint(("campaign_id", "spell_id"), ("spell_definitions.campaign_id", "spell_definitions.id"),
                                name="fk_attack_profiles_spell"),
        sa.CheckConstraint("(character_id IS NULL) <> (monster_id IS NULL)", name=op.f("ck_attack_profiles_subject")),
        sa.CheckConstraint("kind IN ('weapon', 'spell', 'ability')", name=op.f("ck_attack_profiles_kind")),
        sa.CheckConstraint("(item_id IS NULL OR (kind = 'weapon' AND character_id IS NOT NULL)) AND "
                           "(spell_id IS NULL OR (kind = 'spell' AND character_id IS NOT NULL))",
                           name=op.f("ck_attack_profiles_catalog_source")),
        sa.CheckConstraint("attack_bonus BETWEEN -99 AND 99 AND range_cells BETWEEN 1 AND 1024 AND revision >= 0",
                           name=op.f("ck_attack_profiles_values")),
    )
    op.create_index(op.f("ix_attack_profiles_character_id"), "attack_profiles", ["character_id"])
    op.create_index(op.f("ix_attack_profiles_monster_id"), "attack_profiles", ["monster_id"])


def downgrade() -> None:
    op.drop_table("attack_profiles")
    op.drop_constraint(op.f("ck_map_tokens_monster_health"), "map_tokens", type_="check")
    op.drop_constraint("uq_map_tokens_participant", "map_tokens", type_="unique")
    op.drop_index(op.f("ix_map_tokens_participant_id"), table_name="map_tokens")
    op.drop_constraint(op.f("fk_map_tokens_participant_id_encounter_participants"), "map_tokens", type_="foreignkey")
    op.drop_column("map_tokens", "hp_max")
    op.drop_column("map_tokens", "hp_current")
    op.drop_column("map_tokens", "participant_id")
    op.drop_column("map_operations", "result")

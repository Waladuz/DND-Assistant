"""Support saving-throw attack profiles and monster saving throws.

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("attack_profiles", sa.Column("save_ability", sa.String(16), nullable=True))
    op.add_column("attack_profiles", sa.Column("save_dc", sa.Integer(), nullable=True))
    op.add_column("attack_profiles", sa.Column("half_on_success", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_check_constraint(
        op.f("ck_attack_profiles_saving_throw"), "attack_profiles",
        "(save_ability IS NULL AND save_dc IS NULL AND NOT half_on_success) OR "
        "(save_ability IS NOT NULL AND save_dc IS NOT NULL AND save_dc BETWEEN 1 AND 99 AND "
        "save_ability IN ('strength', 'dexterity', 'constitution', 'intelligence', 'wisdom', 'charisma'))",
    )
    op.add_column("monsters", sa.Column("ability_scores", postgresql.JSONB(), server_default="{}", nullable=False))
    op.add_column("monsters", sa.Column("save_overrides", postgresql.JSONB(), server_default="{}", nullable=False))
    op.create_check_constraint(
        op.f("ck_monsters_save_data"), "monsters",
        "jsonb_typeof(ability_scores) = 'object' AND jsonb_typeof(save_overrides) = 'object'",
    )
    op.execute("""
        UPDATE monsters AS monster
        SET ability_scores = (
            SELECT COALESCE(jsonb_object_agg(substr(key, 5), value), '{}'::jsonb)
            FROM jsonb_each(legacy.payload)
            WHERE key IN ('att_strength', 'att_constitution', 'att_intelligence', 'att_wisdom', 'att_charisma')
              AND jsonb_typeof(value) = 'number' AND (value #>> '{}') ~ '^([1-9]|[1-3][0-9]|40)$'
        )
        FROM import_runs AS run JOIN legacy_rows AS legacy ON legacy.run_id = run.id
        WHERE run.campaign_id = monster.campaign_id
          AND legacy.source_table = 'enemies' AND legacy.ordinal = monster.legacy_ordinal
    """)


def downgrade() -> None:
    op.drop_constraint(op.f("ck_monsters_save_data"), "monsters", type_="check")
    op.drop_column("monsters", "save_overrides")
    op.drop_column("monsters", "ability_scores")
    op.drop_constraint(op.f("ck_attack_profiles_saving_throw"), "attack_profiles", type_="check")
    op.drop_column("attack_profiles", "half_on_success")
    op.drop_column("attack_profiles", "save_dc")
    op.drop_column("attack_profiles", "save_ability")

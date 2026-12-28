"""Make preserved weapon and spell combat fields available to the web catalog.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("item_definitions", sa.Column("combat_data", postgresql.JSONB(), nullable=True))
    op.add_column("spell_definitions", sa.Column("combat_data", postgresql.JSONB(), nullable=True))
    op.execute("""
        UPDATE item_definitions item
        SET combat_data = jsonb_strip_nulls(jsonb_build_object(
            'damage', legacy.payload -> 'wep_dam_dice', 'mode', legacy.payload -> 'wep_type',
            'finesse', legacy.payload -> 'wep_prop_finesse', 'reach', legacy.payload -> 'wep_prop_reach',
            'range', legacy.payload -> 'wep_range_min', 'thrown', legacy.payload -> 'wep_range_thrown'
        ))
        FROM legacy_rows legacy JOIN import_runs run ON run.id = legacy.run_id
        WHERE legacy.source_table = 'items' AND legacy.target_id = item.id
            AND run.campaign_id = item.campaign_id AND item.category = 'weapon'
    """)
    op.execute("""
        UPDATE spell_definitions spell
        SET combat_data = jsonb_strip_nulls(jsonb_build_object(
            'attack', legacy.payload -> 'Attack', 'effect', legacy.payload -> 'Damage/Effect'
        ))
        FROM legacy_rows legacy JOIN import_runs run ON run.id = legacy.run_id
        WHERE legacy.source_table = 'spells' AND legacy.target_id = spell.id AND run.campaign_id = spell.campaign_id
    """)
    for table in ("item_definitions", "spell_definitions"):
        op.execute(f"""
            UPDATE {table} copy SET combat_data = source.combat_data
            FROM {table} source
            WHERE source.id = copy.catalog_source_id AND copy.combat_data IS NULL AND source.combat_data IS NOT NULL
        """)


def downgrade() -> None:
    op.drop_column("spell_definitions", "combat_data")
    op.drop_column("item_definitions", "combat_data")

"""Persist manual map visibility in image coordinates.

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("battle_maps", sa.Column("fog_enabled", sa.Boolean(), server_default="false", nullable=False))
    op.add_column("battle_maps", sa.Column("fog_revision", sa.Integer(), server_default="0", nullable=False))
    op.add_column("battle_maps", sa.Column("fog_mask", sa.LargeBinary(), nullable=True))
    op.create_check_constraint(op.f("ck_battle_maps_fog_revision"), "battle_maps", "fog_revision >= 0")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_battle_maps_fog_revision"), "battle_maps", type_="check")
    op.drop_column("battle_maps", "fog_mask")
    op.drop_column("battle_maps", "fog_revision")
    op.drop_column("battle_maps", "fog_enabled")

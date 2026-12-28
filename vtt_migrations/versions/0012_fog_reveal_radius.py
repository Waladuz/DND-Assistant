"""Configure the shared exploration radius for map movement.

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("battle_maps", sa.Column("fog_reveal_radius", sa.Integer(), server_default="2", nullable=False))
    op.create_check_constraint(op.f("ck_battle_maps_fog_reveal_radius"), "battle_maps", "fog_reveal_radius BETWEEN 0 AND 8")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_battle_maps_fog_reveal_radius"), "battle_maps", type_="check")
    op.drop_column("battle_maps", "fog_reveal_radius")

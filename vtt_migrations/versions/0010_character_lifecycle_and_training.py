"""Store roster activation and selected class skills.

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("characters", sa.Column("active", sa.Boolean(), server_default="true", nullable=False))
    op.add_column("characters", sa.Column("class_skills", postgresql.ARRAY(sa.String(28)), server_default="{}", nullable=False))
    op.create_check_constraint(op.f("ck_characters_class_skills"), "characters",
                               "cardinality(class_skills) <= 4 AND array_position(class_skills, NULL) IS NULL")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_characters_class_skills"), "characters", type_="check")
    op.drop_column("characters", "class_skills")
    op.drop_column("characters", "active")

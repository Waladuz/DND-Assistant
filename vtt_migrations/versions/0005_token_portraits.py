"""Persist character and monster token portraits.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "token_portraits",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("character_id", sa.Uuid(), nullable=True),
        sa.Column("monster_id", sa.Uuid(), nullable=True),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("revision", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint("revision >= 0", name=op.f("ck_token_portraits_revision")),
        sa.CheckConstraint("(character_id IS NULL) <> (monster_id IS NULL)", name=op.f("ck_token_portraits_subject")),
        sa.ForeignKeyConstraint(("campaign_id", "character_id"), ("characters.campaign_id", "characters.id"),
                                name="fk_token_portraits_character", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(("campaign_id", "monster_id"), ("monsters.campaign_id", "monsters.id"),
                                name="fk_token_portraits_monster", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_token_portraits")),
        sa.UniqueConstraint("campaign_id", "character_id", name="uq_token_portraits_character"),
        sa.UniqueConstraint("campaign_id", "monster_id", name="uq_token_portraits_monster"),
    )


def downgrade() -> None:
    op.drop_table("token_portraits")

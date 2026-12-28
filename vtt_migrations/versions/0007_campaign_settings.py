"""Record campaign ruleset changes and opt-in catalog sharing.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("campaigns", sa.Column("catalog_shared", sa.Boolean(), server_default="false", nullable=False))
    op.create_table(
        "campaign_ruleset_changes",
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("previous_code", sa.String(32), nullable=False),
        sa.Column("ruleset_code", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(("campaign_id",), ("campaigns.id",),
                                name=op.f("fk_campaign_ruleset_changes_campaign_id_campaigns")),
        sa.ForeignKeyConstraint(("previous_code",), ("ruleset_versions.code",),
                                name=op.f("fk_campaign_ruleset_changes_previous_code_ruleset_versions")),
        sa.ForeignKeyConstraint(("ruleset_code",), ("ruleset_versions.code",),
                                name=op.f("fk_campaign_ruleset_changes_ruleset_code_ruleset_versions")),
        sa.ForeignKeyConstraint(("actor_id",), ("users.id",), name=op.f("fk_campaign_ruleset_changes_actor_id_users")),
        sa.PrimaryKeyConstraint("campaign_id", "revision", name=op.f("pk_campaign_ruleset_changes")),
    )
    for table in ("item_definitions", "spell_definitions"):
        op.add_column(table, sa.Column("catalog_source_id", sa.Uuid(), nullable=True))
        op.create_foreign_key(op.f(f"fk_{table}_catalog_source_id_{table}"), table, table,
                              ["catalog_source_id"], ["id"])
        op.create_unique_constraint(f"uq_{table}_campaign_catalog_source", table, ["campaign_id", "catalog_source_id"])


def downgrade() -> None:
    for table in ("spell_definitions", "item_definitions"):
        op.drop_constraint(f"uq_{table}_campaign_catalog_source", table, type_="unique")
        op.drop_constraint(op.f(f"fk_{table}_catalog_source_id_{table}"), table, type_="foreignkey")
        op.drop_column(table, "catalog_source_id")
    op.drop_table("campaign_ruleset_changes")
    op.drop_column("campaigns", "catalog_shared")

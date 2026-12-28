"""Pin campaign rules and store the selected character subclass.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    versions = op.create_table(
        "ruleset_versions",
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("edition", sa.String(16), nullable=False),
        sa.Column("version", sa.String(16), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("license_code", sa.String(32), nullable=True),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_ruleset_versions")),
        sa.UniqueConstraint("edition", "version", name=op.f("uq_ruleset_versions_edition")),
    )
    op.bulk_insert(versions, [
        {"code": "legacy", "edition": "legacy", "version": "1", "source_url": None, "license_code": None},
        {"code": "srd-5.1", "edition": "2014", "version": "5.1", "license_code": "CC-BY-4.0",
         "source_url": "https://media.dndbeyond.com/compendium-images/srd/5.1/SRD_CC_v5.1.pdf"},
        {"code": "srd-5.2.1", "edition": "2024", "version": "5.2.1", "license_code": "CC-BY-4.0",
         "source_url": "https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf"},
    ])
    op.create_foreign_key(op.f("fk_campaigns_ruleset_code_ruleset_versions"), "campaigns", "ruleset_versions",
                          ["ruleset_code"], ["code"])
    op.add_column("characters", sa.Column("subclass_code", sa.String(32), nullable=True))


def downgrade() -> None:
    op.drop_column("characters", "subclass_code")
    op.drop_constraint(op.f("fk_campaigns_ruleset_code_ruleset_versions"), "campaigns", type_="foreignkey")
    op.drop_table("ruleset_versions")

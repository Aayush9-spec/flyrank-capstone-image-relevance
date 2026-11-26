"""add tenant isolation

Revision ID: 8b381f1163a2
Revises: 951bd8e0d632
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8b381f1163a2"
down_revision: Union[str, Sequence[str], None] = "951bd8e0d632"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create tenants table.
    op.create_table(
        "tenants",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("slug", sa.String(150), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("slug", name="uq_tenants_slug"),
    )

    # 2. Create the default tenant.
    op.execute(
        """
        INSERT INTO tenants (name, slug)
        VALUES ('Default Tenant', 'default')
        """
    )

    # 3. Add nullable tenant IDs first.
    for table in ("images", "posts", "suggestions"):
        op.add_column(
            table,
            sa.Column("tenant_id", sa.Integer(), nullable=True),
        )

    # 4. Backfill existing records.
    for table in ("images", "posts", "suggestions"):
        op.execute(
            f"""
            UPDATE {table}
            SET tenant_id = (
                SELECT id FROM tenants WHERE slug = 'default'
            )
            WHERE tenant_id IS NULL
            """
        )

    # 5. Enforce foreign keys and NOT NULL.
    for table in ("images", "posts", "suggestions"):
        op.alter_column(
            table,
            "tenant_id",
            existing_type=sa.Integer(),
            nullable=False,
        )

        op.create_index(
            f"ix_{table}_tenant_id",
            table,
            ["tenant_id"],
        )

        op.create_foreign_key(
            f"fk_{table}_tenant_id_tenants",
            table,
            "tenants",
            ["tenant_id"],
            ["id"],
            ondelete="CASCADE",
        )


def downgrade() -> None:
    for table in ("suggestions", "posts", "images"):
        op.drop_constraint(
            f"fk_{table}_tenant_id_tenants",
            table,
            type_="foreignkey",
        )
        op.drop_index(f"ix_{table}_tenant_id", table_name=table)
        op.drop_column(table, "tenant_id")

    op.drop_table("tenants")

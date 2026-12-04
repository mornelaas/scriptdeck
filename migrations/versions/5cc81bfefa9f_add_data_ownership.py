"""add data ownership

Revision ID: 5cc81bfefa9f
Revises: b5c09a2d3200
Create Date: 2026-12-02 22:47:03.417571

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5cc81bfefa9f"
down_revision: str | Sequence[str] | None = "b5c09a2d3200"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("DELETE FROM scripts WHERE creator_id IS NULL")
    op.alter_column("scripts", "creator_id", existing_type=sa.INTEGER(), nullable=False)

    op.add_column("creators", sa.Column("owner_id", sa.Integer(), nullable=True))
    op.create_index(
        op.f("ix_creators_owner_id"), "creators", ["owner_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_creators_owner_id_users"), "creators", "users", ["owner_id"], ["id"]
    )

    op.execute(
        """
        UPDATE creators
        SET owner_id = (
            SELECT id FROM users WHERE role = 'agency_admin' ORDER BY id LIMIT 1
        )
        WHERE owner_id IS NULL
        """
    )

    op.alter_column("creators", "owner_id", existing_type=sa.Integer(), nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    # Scripts deleted in upgrade() cannot be restored.
    op.alter_column("scripts", "creator_id", existing_type=sa.INTEGER(), nullable=True)
    op.drop_constraint(
        op.f("fk_creators_owner_id_users"), "creators", type_="foreignkey"
    )
    op.drop_index(op.f("ix_creators_owner_id"), table_name="creators")
    op.drop_column("creators", "owner_id")

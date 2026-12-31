"""add session_version to teams and admins for logout revocation

Revision ID: 57b2bed54fa7
Revises: da134d99cff5
Create Date: 2026-12-31 05:47:25.933634

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import app.models  # UTCDateTime columns autogenerate as app.models.UTCDateTime(...)


# revision identifiers, used by Alembic.
revision: str = '57b2bed54fa7'
down_revision: Union[str, Sequence[str], None] = 'da134d99cff5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("teams", sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("admins", sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("admins", "session_version")
    op.drop_column("teams", "session_version")

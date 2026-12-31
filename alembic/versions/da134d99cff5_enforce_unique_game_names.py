"""enforce unique game names

Revision ID: da134d99cff5
Revises: 654ffd1545d0
Create Date: 2026-12-31 05:45:15.444700

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import app.models  # UTCDateTime columns autogenerate as app.models.UTCDateTime(...)


# revision identifiers, used by Alembic.
revision: str = 'da134d99cff5'
down_revision: Union[str, Sequence[str], None] = '654ffd1545d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Resolve any pre-existing duplicate names before the unique index can
    # be created -- admin "Create Game" had no uniqueness check until now
    # (confirmed live: two games named "qa-tester-game-1" both exist).
    # Keep the oldest row's name as-is; rename every later duplicate by
    # appending its own id, which is guaranteed unique and keeps the game
    # identifiable rather than silently renamed to something unrelated.
    op.execute(
        """
        UPDATE games
        SET name = name || ' (' || id || ')'
        WHERE id NOT IN (
            SELECT MIN(id) FROM games GROUP BY name
        )
        """
    )
    with op.batch_alter_table("games") as batch_op:
        batch_op.create_unique_constraint("uq_games_name", ["name"])


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("games") as batch_op:
        batch_op.drop_constraint("uq_games_name", type_="unique")

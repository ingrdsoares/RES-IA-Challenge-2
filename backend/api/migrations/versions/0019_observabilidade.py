"""Horários de início e fim em operações e etapas; views do esquema observabilidade."""

import sqlalchemy as sa
from alembic import op
from app.observabilidade.views import criar_views

revision = "0019_observabilidade"
down_revision = "0018_reminders"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("operations", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("operations", sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("agent_steps", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "agent_steps", sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True)
    )
    criar_views(op.get_bind())


def downgrade():
    op.execute("DROP SCHEMA IF EXISTS observabilidade CASCADE")
    op.drop_column("agent_steps", "finished_at")
    op.drop_column("agent_steps", "started_at")
    op.drop_column("operations", "finished_at")
    op.drop_column("operations", "started_at")

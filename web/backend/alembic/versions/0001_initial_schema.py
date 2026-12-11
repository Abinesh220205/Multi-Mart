"""Initial schema: all 27 required tables plus supporting tables.

Revision ID: 0001
Revises:
Create Date: 2026-11-16

The baseline creates the schema from the declarative metadata as it exists at this revision
(tables, UNIQUE/CHECK/FK constraints and indexes are all declared on the models).  Every later schema
change must be a normal incremental migration:  alembic revision --autogenerate -m "describe change"
"""
from alembic import op

import app.models  # noqa: F401
from app.core.database import Base

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())

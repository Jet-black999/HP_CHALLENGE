"""Store the curated, versioned technical corpus."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY

from alembic import op
from app.db.vector import Vector

revision = "0003_technical_corpus"
down_revision = "0002_telemetry"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "documents",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("title", sa.String(256), nullable=False),
        sa.Column("source_url", sa.String(2048), nullable=False),
        sa.Column("source_version", sa.String(128), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("embedding_digest", sa.String(64), nullable=False),
    )
    op.create_table(
        "document_chunks",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column(
            "document_id",
            sa.String(64),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("content_en", sa.String(), nullable=False),
        sa.Column("content_pt", sa.String(), nullable=False),
        sa.Column("models", ARRAY(sa.String(32)), nullable=False),
        sa.Column("topics", ARRAY(sa.String(32)), nullable=False),
        sa.Column("embedding", Vector(1024), nullable=False),
    )


def downgrade():
    op.drop_table("document_chunks")
    op.drop_table("documents")

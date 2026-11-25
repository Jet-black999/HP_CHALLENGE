"""Create simulated inventory and enable vector support."""

import sqlalchemy as sa

from alembic import op

revision = "0001_inventory"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "gpu_models",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("manufacturer", sa.String(64), nullable=False),
        sa.Column("model", sa.String(128), nullable=False, unique=True),
        sa.Column("memory_gb", sa.Integer(), nullable=False),
        sa.CheckConstraint("memory_gb > 0", name="ck_gpu_models_memory"),
    )
    op.create_table(
        "gpu_devices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("model_id", sa.Integer(), sa.ForeignKey("gpu_models.id"), nullable=False),
        sa.Column("identifier", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("available_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "status IN ('AVAILABLE', 'IN_USE', 'MAINTENANCE')", name="ck_gpu_devices_status"
        ),
    )
    op.create_index("ix_gpu_devices_model_id", "gpu_devices", ["model_id"])


def downgrade():
    op.drop_table("gpu_devices")
    op.drop_table("gpu_models")
    # The vector extension can be shared with other application tables; retain it.

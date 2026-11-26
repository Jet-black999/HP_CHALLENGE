"""Add durable run metadata without changing inventory state."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0002_telemetry"
down_revision = "0001_inventory"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "chat_runs",
        sa.Column("run_id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("origin", sa.String(16), nullable=False),
        sa.Column("model", sa.String(128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=True),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.CheckConstraint("origin IN ('interactive', 'evaluation')", name="ck_chat_runs_origin"),
        sa.CheckConstraint(
            "status IN ('success', 'error', 'cancelled')", name="ck_chat_runs_status"
        ),
    )
    op.create_index("ix_chat_runs_started_at", "chat_runs", ["started_at"])
    for table in ("tool_calls", "llm_calls"):
        op.create_table(
            table,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("run_id", sa.Uuid(), sa.ForeignKey("chat_runs.run_id"), nullable=False),
            sa.Column("sequence", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(64), nullable=False),
            sa.Column("duration_ms", sa.Float(), nullable=False),
            sa.Column("status", sa.String(16), nullable=False),
            sa.Column("arguments", JSONB(), nullable=True),
            sa.Column("evidence_ids", JSONB(), nullable=False),
            sa.Column("prompt_eval_count", sa.Integer(), nullable=True),
            sa.Column("eval_count", sa.Integer(), nullable=True),
            sa.Column("load_duration_ms", sa.Float(), nullable=True),
            sa.Column("prompt_eval_duration_ms", sa.Float(), nullable=True),
            sa.Column("eval_duration_ms", sa.Float(), nullable=True),
        )
        op.create_index(f"ix_{table}_run_id", table, ["run_id"])


def downgrade():
    op.drop_table("llm_calls")
    op.drop_table("tool_calls")
    op.drop_table("chat_runs")

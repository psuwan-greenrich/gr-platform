"""initial schema"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "cameras",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("path", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(200), nullable=False),
        sa.Column("notes", sa.String(500), nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False),
        sa.Column("record_mode", sa.String(10), nullable=False),
        sa.Column("record_value", sa.String(20), nullable=False),
        sa.Column("retention_days", sa.Integer, nullable=False),
        sa.Column("expected_kbps", sa.Integer, nullable=False),
        sa.Column("measured_kbps", sa.Float, nullable=False),
        sa.Column("segment_seconds", sa.Integer, nullable=False),
        sa.Column("created_at", TS, nullable=False),
    )
    op.create_table(
        "stream_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("camera_id", sa.Integer, sa.ForeignKey("cameras.id", ondelete="CASCADE")),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("detail", sa.String(500), nullable=False),
        sa.Column("at", TS, nullable=False),
    )
    op.create_index("ix_stream_events_camera_id", "stream_events", ["camera_id"])
    op.create_index("ix_stream_events_at", "stream_events", ["at"])
    op.create_table(
        "segments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("camera_id", sa.Integer, sa.ForeignKey("cameras.id", ondelete="CASCADE"), nullable=False),
        sa.Column("filename", sa.String(300), nullable=False, unique=True),
        sa.Column("start_at", TS, nullable=False),
        sa.Column("end_at", TS, nullable=False),
        sa.Column("size", sa.BigInteger, nullable=False),
        sa.Column("complete", sa.Boolean, nullable=False),
        sa.Column("reason", sa.String(20), nullable=False),
    )
    op.create_index("ix_segments_camera_id", "segments", ["camera_id"])
    op.create_index("ix_segments_start_at", "segments", ["start_at"])


def downgrade() -> None:
    op.drop_table("segments")
    op.drop_table("stream_events")
    op.drop_table("cameras")

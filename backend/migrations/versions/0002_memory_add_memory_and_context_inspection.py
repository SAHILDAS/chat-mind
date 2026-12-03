"""add memory and context inspection"""

import sqlalchemy as sa
from alembic import op

revision = "0002_memory"
down_revision = "0001_chat"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "conversation_summaries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("end_sequence", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("sources", sa.JSON(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["conversations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("conversation_id", "end_sequence"),
    )
    op.create_table(
        "memories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("shared_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("embedding", sa.JSON(), nullable=False),
        sa.Column("embedding_model", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["conversations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_memories_conversation_id"),
        "memories",
        ["conversation_id"],
        unique=False,
    )
    op.create_table(
        "context_snapshots",
        sa.Column("message_id", sa.Uuid(), nullable=False),
        sa.Column("report", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("message_id"),
    )
    op.add_column(
        "conversations",
        sa.Column(
            "memory_strategy",
            sa.String(length=20),
            server_default="none",
            nullable=False,
        ),
    )
    op.add_column(
        "conversations",
        sa.Column("window_turns", sa.Integer(), server_default="3", nullable=False),
    )
    op.add_column(
        "conversations",
        sa.Column(
            "context_window", sa.Integer(), server_default="4096", nullable=False
        ),
    )
    op.add_column(
        "conversations",
        sa.Column("top_k", sa.Integer(), server_default="3", nullable=False),
    )
    op.add_column(
        "conversations",
        sa.Column(
            "similarity_threshold", sa.Float(), server_default="0.25", nullable=False
        ),
    )
    op.add_column(
        "conversations",
        sa.Column(
            "shared_memory_enabled",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column(
        "conversations",
        sa.Column(
            "provider", sa.String(length=20), server_default="mock", nullable=False
        ),
    )


def downgrade():
    op.drop_column("conversations", "provider")
    op.drop_column("conversations", "shared_memory_enabled")
    op.drop_column("conversations", "similarity_threshold")
    op.drop_column("conversations", "top_k")
    op.drop_column("conversations", "context_window")
    op.drop_column("conversations", "window_turns")
    op.drop_column("conversations", "memory_strategy")
    op.drop_table("context_snapshots")
    op.drop_index(op.f("ix_memories_conversation_id"), table_name="memories")
    op.drop_table("memories")
    op.drop_table("conversation_summaries")

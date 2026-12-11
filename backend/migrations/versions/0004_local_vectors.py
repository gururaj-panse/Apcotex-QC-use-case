"""Optional PostgreSQL vector storage for Docker-free local demos."""

import sqlalchemy as sa
from alembic import op

revision = "0004_local_vectors"
down_revision = "0003_email_uniqueness"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "local_vector_points",
        sa.Column("collection", sa.String(100), primary_key=True),
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("complaint_id", sa.String(80), nullable=False),
        sa.Column("vector", sa.JSON(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
    )
    op.create_index("ix_local_vector_points_complaint_id", "local_vector_points", ["complaint_id"])


def downgrade():
    op.drop_index("ix_local_vector_points_complaint_id", "local_vector_points")
    op.drop_table("local_vector_points")

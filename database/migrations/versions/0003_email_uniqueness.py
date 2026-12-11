"""Guard concurrent exact-message imports within each plant.

Revision ID: 0003_email_uniqueness
Revises: 0002_case_pipeline
"""

from alembic import op

revision = "0003_email_uniqueness"
down_revision = "0002_case_pipeline"
branch_labels = None
depends_on = None


def upgrade():
    op.create_unique_constraint("uq_email_plant_sha256", "email_messages", ["plant", "sha256"])


def downgrade():
    op.drop_constraint("uq_email_plant_sha256", "email_messages", type_="unique")

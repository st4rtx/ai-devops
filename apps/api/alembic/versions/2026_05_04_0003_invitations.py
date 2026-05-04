"""invitations table

Revision ID: 0003_invitations
Revises: 0002_tenant_ns_bucket
Create Date: 2026-05-04
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0003_invitations"
down_revision: Union[str, None] = "0002_tenant_ns_bucket"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "platform"


def upgrade() -> None:
    op.create_table(
        "invitations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            UUID(as_uuid=True),
            sa.ForeignKey(f"{SCHEMA}.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("role", sa.String(40), nullable=False, server_default="member"),
        sa.Column("token", sa.String(120), nullable=False, unique=True),
        sa.Column("invited_by", UUID(as_uuid=True)),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "email", name="uq_tenant_invite_email"),
        schema=SCHEMA,
    )
    op.create_index("ix_invitations_token", "invitations", ["token"], schema=SCHEMA)


def downgrade() -> None:
    op.drop_index("ix_invitations_token", "invitations", schema=SCHEMA)
    op.drop_table("invitations", schema=SCHEMA)

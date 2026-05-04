"""tenant namespace and bucket fields

Revision ID: 0002_tenant_ns_bucket
Revises: 0001_initial_platform
Create Date: 2026-05-04
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_tenant_ns_bucket"
down_revision: Union[str, None] = "0001_initial_platform"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "platform"


def upgrade() -> None:
    op.add_column("tenants", sa.Column("namespace", sa.String(80)), schema=SCHEMA)
    op.add_column("tenants", sa.Column("bucket", sa.String(80)), schema=SCHEMA)


def downgrade() -> None:
    op.drop_column("tenants", "bucket", schema=SCHEMA)
    op.drop_column("tenants", "namespace", schema=SCHEMA)

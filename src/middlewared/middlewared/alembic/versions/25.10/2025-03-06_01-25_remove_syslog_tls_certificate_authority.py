# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
""" Remove syslog_tls_certificate_authority

Revision ID: a156968d5cbb
Revises: 616c19f82016
Create Date: 2025-03-06 01:25:41.245074+00:00

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a156968d5cbb'
down_revision = '616c19f82016'
branch_labels = None
depends_on = None


def upgrade():
    # Golden Gate retains the pre-25.10 configuration and management surface.
    pass


def downgrade():
    pass

# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Add operator-selected update risk profile.

Revision ID: 5a8e32d44c70
Revises: 08febd74cdf9
"""
from alembic import op
import sqlalchemy as sa


revision = '5a8e32d44c70'
down_revision = '08febd74cdf9'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('system_update', sa.Column(
        'upd_profile', sa.String(length=20), nullable=False, server_default='GENERAL',
    ))


def downgrade():
    op.drop_column('system_update', 'upd_profile')

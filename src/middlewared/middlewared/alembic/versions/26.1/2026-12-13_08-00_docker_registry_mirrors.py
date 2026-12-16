# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""Add Docker registry mirror settings.

Revision ID: a97d4e21b835
Revises: 9fbe2e3c32b6
"""

from alembic import op
import sqlalchemy as sa


revision = 'a97d4e21b835'
down_revision = '9fbe2e3c32b6'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('services_docker', schema=None) as batch_op:
        batch_op.add_column(sa.Column('secure_registry_mirrors', sa.Text(), nullable=False, server_default='[]'))
        batch_op.add_column(sa.Column('insecure_registry_mirrors', sa.Text(), nullable=False, server_default='[]'))


def downgrade():
    with op.batch_alter_table('services_docker', schema=None) as batch_op:
        batch_op.drop_column('secure_registry_mirrors')
        batch_op.drop_column('insecure_registry_mirrors')

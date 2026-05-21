from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = '4c58ef3fabbd'
down_revision = 'b3f2f838145d'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('sys_users', sa.Column('is_admin', sa.Boolean(), server_default=sa.text('0'), nullable=False))
    op.add_column('sys_users', sa.Column('bio', sa.String(length=255), nullable=True))
    op.add_column('sys_users', sa.Column('avatar_url', sa.String(length=512), nullable=True))
    op.add_column('sys_users', sa.Column('is_active', sa.Boolean(), server_default=sa.text('1'), nullable=False))


def downgrade() -> None:
    op.drop_column('sys_users', 'is_active')
    op.drop_column('sys_users', 'avatar_url')
    op.drop_column('sys_users', 'bio')
    op.drop_column('sys_users', 'is_admin')

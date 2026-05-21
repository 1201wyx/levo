from alembic import op
import sqlalchemy as sa

revision = '8a2f1f7d9a10'
down_revision = '4c58ef3fabbd'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('sys_users', sa.Column('age', sa.Integer(), nullable=True))
    op.add_column('sys_users', sa.Column('birthday', sa.Date(), nullable=True))
    op.add_column('sys_users', sa.Column('zodiac', sa.String(length=16), nullable=True))
    op.add_column('sys_users', sa.Column('phone', sa.String(length=32), nullable=True))


def downgrade() -> None:
    op.drop_column('sys_users', 'phone')
    op.drop_column('sys_users', 'zodiac')
    op.drop_column('sys_users', 'birthday')
    op.drop_column('sys_users', 'age')


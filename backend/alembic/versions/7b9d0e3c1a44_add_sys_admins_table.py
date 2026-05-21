from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision = "7b9d0e3c1a44"
down_revision = "5a6c8d1e2f30"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sys_admins",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role_name", sa.String(length=64), nullable=False, server_default=sa.text("'admin'")),
        sa.Column("permissions", mysql.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["sys_users.id"]),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_sys_admins_user_id", "sys_admins", ["user_id"])
    op.execute(
        "INSERT IGNORE INTO sys_admins (user_id, role_name, created_at) "
        "SELECT id, 'admin', now() FROM sys_users WHERE is_admin = 1"
    )


def downgrade() -> None:
    op.drop_index("ix_sys_admins_user_id", table_name="sys_admins")
    op.drop_table("sys_admins")


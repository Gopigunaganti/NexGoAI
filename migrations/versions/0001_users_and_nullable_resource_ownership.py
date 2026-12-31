"""Add user accounts and nullable resource ownership.

Revision ID: 0001_users_and_ownership
Revises:
"""
from alembic import op
import sqlalchemy as sa


revision = "0001_users_and_ownership"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "users" not in inspector.get_table_names():
        op.create_table(
            "users",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("email", sa.String(length=320), nullable=False),
            sa.Column("password_hash", sa.String(length=255), nullable=False),
            sa.Column(
                "is_active",
                sa.Boolean(),
                server_default=sa.text("true"),
                nullable=False,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("email", name="uq_users_email"),
        )

    for table_name in ("conversations", "documents"):
        inspector = sa.inspect(bind)
        column_names = {
            column["name"] for column in inspector.get_columns(table_name)
        }
        if "user_id" not in column_names:
            op.add_column(
                table_name,
                sa.Column("user_id", sa.String(length=36), nullable=True),
            )

        inspector = sa.inspect(bind)
        foreign_key_exists = any(
            foreign_key.get("referred_table") == "users"
            and foreign_key.get("constrained_columns") == ["user_id"]
            for foreign_key in inspector.get_foreign_keys(table_name)
        )
        if not foreign_key_exists:
            op.create_foreign_key(
                f"fk_{table_name}_user_id_users",
                table_name,
                "users",
                ["user_id"],
                ["id"],
                ondelete="RESTRICT",
            )

        index_exists = any(
            index.get("column_names") == ["user_id"]
            for index in inspector.get_indexes(table_name)
        )
        if not index_exists:
            op.create_index(
                f"ix_{table_name}_user_id",
                table_name,
                ["user_id"],
            )


def downgrade() -> None:
    raise RuntimeError(
        "Automatic downgrade is disabled because it could remove user accounts "
        "or ownership data. Restore a verified pre-authentication backup instead."
    )

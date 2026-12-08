"""Add multi-tenant per-admin isolation and check-out columns

Revision ID: 002_multi_tenant_admin_isolation
Revises: 001_initial_tables
Create Date: 2026-12-07 09:42:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = '002_multi_tenant_admin_isolation'
down_revision: Union[str, None] = '001_initial_tables'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    # 1. Admins: add optional organization_name
    admin_cols = {c["name"] for c in inspector.get_columns("admins")}
    if "organization_name" not in admin_cols:
        op.add_column("admins", sa.Column("organization_name", sa.String(length=120), nullable=True))

    # Ensure there is at least one admin row if users or settings already exist
    res = bind.execute(sa.text("SELECT id FROM admins ORDER BY id ASC LIMIT 1")).fetchone()
    default_admin_id = res[0] if res else None

    # 2. Attendance Records: ensure check_out_at & attendance_type exist
    att_cols = {c["name"] for c in inspector.get_columns("attendance_records")}
    if "check_out_at" not in att_cols:
        op.add_column("attendance_records", sa.Column("check_out_at", sa.DateTime(), nullable=True))
    if "attendance_type" not in att_cols:
        op.add_column(
            "attendance_records",
            sa.Column("attendance_type", sa.String(length=10), nullable=False, server_default="CHECK_IN"),
        )
        op.create_index(op.f("ix_attendance_records_attendance_type"), "attendance_records", ["attendance_type"], unique=False)

    # Update unique constraint on attendance_records if old one exists
    att_indexes = {idx["name"] for idx in inspector.get_indexes("attendance_records")}
    att_uqs = {uq["name"] for uq in inspector.get_unique_constraints("attendance_records")}
    if "uq_user_attendance_date_session" in att_uqs or "uq_user_attendance_date_session" in att_indexes:
        try:
            op.drop_constraint("uq_user_attendance_date_session", "attendance_records", type_="unique")
        except Exception:
            pass
    if "uq_user_date_session_type" not in att_uqs:
        try:
            op.create_unique_constraint(
                "uq_user_date_session_type",
                "attendance_records",
                ["user_id", "attendance_date", "session_code", "attendance_type"],
            )
        except Exception:
            pass

    # 3. Users: scope identity_number and email per admin_id
    user_cols = {c["name"] for c in inspector.get_columns("users")}
    if "admin_id" not in user_cols:
        op.add_column("users", sa.Column("admin_id", sa.Integer(), nullable=True))
        if default_admin_id is not None:
            bind.execute(sa.text("UPDATE users SET admin_id = :aid WHERE admin_id IS NULL"), {"aid": default_admin_id})
        op.alter_column("users", "admin_id", existing_type=sa.Integer(), nullable=False)
        op.create_foreign_key("fk_users_admin_id", "users", "admins", ["admin_id"], ["id"], ondelete="CASCADE")
        op.create_index(op.f("ix_users_admin_id"), "users", ["admin_id"], unique=False)

        for idx_name in ("ix_users_identity_number", "ix_users_email"):
            try:
                op.drop_index(idx_name, table_name="users")
            except Exception:
                pass
        op.create_index(op.f("ix_users_identity_number"), "users", ["identity_number"], unique=False)
        op.create_index(op.f("ix_users_email"), "users", ["email"], unique=False)
        op.create_unique_constraint("uq_admin_identity_number", "users", ["admin_id", "identity_number"])
        op.create_unique_constraint("uq_admin_email", "users", ["admin_id", "email"])

    # 4. System Settings: scope key per admin_id
    setting_cols = {c["name"] for c in inspector.get_columns("system_settings")}
    if "admin_id" not in setting_cols:
        op.add_column("system_settings", sa.Column("admin_id", sa.Integer(), nullable=True))
        if default_admin_id is not None:
            bind.execute(sa.text("UPDATE system_settings SET admin_id = :aid WHERE admin_id IS NULL"), {"aid": default_admin_id})
        op.alter_column("system_settings", "admin_id", existing_type=sa.Integer(), nullable=False)
        op.create_foreign_key("fk_settings_admin_id", "system_settings", "admins", ["admin_id"], ["id"], ondelete="CASCADE")
        op.create_index(op.f("ix_system_settings_admin_id"), "system_settings", ["admin_id"], unique=False)

        try:
            op.drop_index("ix_system_settings_key", table_name="system_settings")
        except Exception:
            pass
        op.create_index(op.f("ix_system_settings_key"), "system_settings", ["key"], unique=False)
        op.create_unique_constraint("uq_admin_setting_key", "system_settings", ["admin_id", "key"])


def downgrade() -> None:
    op.drop_constraint("uq_admin_setting_key", "system_settings", type_="unique")
    op.drop_constraint("fk_settings_admin_id", "system_settings", type_="foreignkey")
    op.drop_index(op.f("ix_system_settings_admin_id"), table_name="system_settings")
    op.drop_column("system_settings", "admin_id")

    op.drop_constraint("uq_admin_email", "users", type_="unique")
    op.drop_constraint("uq_admin_identity_number", "users", type_="unique")
    op.drop_constraint("fk_users_admin_id", "users", type_="foreignkey")
    op.drop_index(op.f("ix_users_admin_id"), table_name="users")
    op.drop_column("users", "admin_id")

    op.drop_column("admins", "organization_name")

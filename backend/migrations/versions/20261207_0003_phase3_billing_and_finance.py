"""phase3_billing_and_finance

Revision ID: 0003_phase3_billing_and_finance
Revises: 0002_phase2_core_operations
Create Date: 2026-12-07 22:40:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003_phase3_billing_and_finance"
down_revision: Union[str, Sequence[str], None] = "0002_phase2_core_operations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pricing_mode = postgresql.ENUM(
        "tax_exclusive",
        "tax_inclusive",
        name="pricing_mode",
        create_type=False,
    )
    pricing_mode.create(op.get_bind(), checkfirst=True)

    invoice_status = postgresql.ENUM(
        "draft",
        "issued",
        "partially_paid",
        "paid",
        "cancelled",
        name="invoice_status",
        create_type=False,
    )
    invoice_status.create(op.get_bind(), checkfirst=True)

    invoice_payment_method = postgresql.ENUM(
        "cash",
        "upi",
        "bank_transfer",
        "card",
        "cheque",
        name="invoice_payment_method",
        create_type=False,
    )
    invoice_payment_method.create(op.get_bind(), checkfirst=True)

    account_type = postgresql.ENUM(
        "asset",
        "liability",
        "equity",
        "revenue",
        "expense",
        name="account_type",
        create_type=False,
    )
    account_type.create(op.get_bind(), checkfirst=True)

    journal_entry_status = postgresql.ENUM(
        "draft",
        "posted",
        name="journal_entry_status",
        create_type=False,
    )
    journal_entry_status.create(op.get_bind(), checkfirst=True)

    # Add hsn_sac to products
    op.add_column("products", sa.Column("hsn_sac", sa.String(length=16), nullable=True))
    op.create_index(op.f("ix_products_hsn_sac"), "products", ["hsn_sac"], unique=False)

    # Invoices
    op.create_table(
        "invoices",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sale_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("invoice_number", sa.String(length=40), nullable=True),
        sa.Column("invoice_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("place_of_supply_state", sa.String(length=8), nullable=False),
        sa.Column("pricing_mode", pricing_mode, nullable=False),
        sa.Column("status", invoice_status, nullable=False),
        sa.Column("subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cgst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("sgst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("igst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("grand_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("amount_paid", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("balance_due", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customers.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["sale_id"], ["sales.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id", "invoice_number", name="uq_invoices_business_number"
        ),
    )
    op.create_index(
        op.f("ix_invoices_branch_id"), "invoices", ["branch_id"], unique=False
    )
    op.create_index(
        op.f("ix_invoices_business_id"), "invoices", ["business_id"], unique=False
    )
    op.create_index(
        op.f("ix_invoices_customer_id"), "invoices", ["customer_id"], unique=False
    )
    op.create_index(
        op.f("ix_invoices_invoice_number"),
        "invoices",
        ["invoice_number"],
        unique=False,
    )
    op.create_index(op.f("ix_invoices_sale_id"), "invoices", ["sale_id"], unique=False)
    op.create_index(op.f("ix_invoices_status"), "invoices", ["status"], unique=False)

    # Invoice Items
    op.create_table(
        "invoice_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("hsn_sac", sa.String(length=16), nullable=True),
        sa.Column("quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("taxable_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_rate", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("cgst_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("sgst_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("igst_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("line_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_invoice_items_invoice_id"),
        "invoice_items",
        ["invoice_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_invoice_items_product_id"),
        "invoice_items",
        ["product_id"],
        unique=False,
    )

    # Payments
    op.create_table(
        "payments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("method", invoice_payment_method, nullable=False),
        sa.Column("reference_number", sa.String(length=80), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customers.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_payments_business_id"), "payments", ["business_id"], unique=False
    )
    op.create_index(
        op.f("ix_payments_created_at"), "payments", ["created_at"], unique=False
    )
    op.create_index(
        op.f("ix_payments_customer_id"), "payments", ["customer_id"], unique=False
    )
    op.create_index(
        op.f("ix_payments_invoice_id"), "payments", ["invoice_id"], unique=False
    )

    # Credit Notes
    op.create_table(
        "credit_notes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("credit_note_number", sa.String(length=40), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cgst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("sgst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("igst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id",
            "credit_note_number",
            name="uq_credit_notes_business_number",
        ),
    )
    op.create_index(
        op.f("ix_credit_notes_business_id"),
        "credit_notes",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_credit_notes_created_at"),
        "credit_notes",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_credit_notes_invoice_id"),
        "credit_notes",
        ["invoice_id"],
        unique=False,
    )

    # Debit Notes
    op.create_table(
        "debit_notes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("debit_note_number", sa.String(length=40), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("cgst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("sgst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("igst_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["supplier_id"], ["suppliers.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id", "debit_note_number", name="uq_debit_notes_business_number"
        ),
    )
    op.create_index(
        op.f("ix_debit_notes_business_id"),
        "debit_notes",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_debit_notes_created_at"),
        "debit_notes",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_debit_notes_supplier_id"),
        "debit_notes",
        ["supplier_id"],
        unique=False,
    )

    # Accounts (Chart of Accounts)
    op.create_table(
        "accounts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("account_type", account_type, nullable=False),
        sa.Column(
            "is_system",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("business_id", "code", name="uq_accounts_business_code"),
    )
    op.create_index(
        op.f("ix_accounts_account_type"), "accounts", ["account_type"], unique=False
    )
    op.create_index(
        op.f("ix_accounts_business_id"), "accounts", ["business_id"], unique=False
    )
    op.create_index(op.f("ix_accounts_code"), "accounts", ["code"], unique=False)

    # Financial Periods
    op.create_table(
        "financial_periods",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column(
            "is_closed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id", "name", name="uq_financial_periods_business_name"
        ),
    )
    op.create_index(
        op.f("ix_financial_periods_business_id"),
        "financial_periods",
        ["business_id"],
        unique=False,
    )

    # Journal Entries
    op.create_table(
        "journal_entries",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entry_number", sa.String(length=40), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("status", journal_entry_status, nullable=False),
        sa.Column("reference_type", sa.String(length=64), nullable=True),
        sa.Column("reference_id", sa.String(length=64), nullable=True),
        sa.Column("memo", sa.Text(), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id", "entry_number", name="uq_journal_entries_business_number"
        ),
    )
    op.create_index(
        op.f("ix_journal_entries_business_id"),
        "journal_entries",
        ["business_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_journal_entries_created_at"),
        "journal_entries",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_journal_entries_entry_date"),
        "journal_entries",
        ["entry_date"],
        unique=False,
    )
    op.create_index(
        op.f("ix_journal_entries_entry_number"),
        "journal_entries",
        ["entry_number"],
        unique=False,
    )

    # Journal Lines
    op.create_table(
        "journal_lines",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("journal_entry_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("account_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("debit_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("credit_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.CheckConstraint(
            "debit_amount >= 0", name="ck_journal_lines_debit_non_negative"
        ),
        sa.CheckConstraint(
            "credit_amount >= 0", name="ck_journal_lines_credit_non_negative"
        ),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["journal_entry_id"], ["journal_entries.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_journal_lines_account_id"),
        "journal_lines",
        ["account_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_journal_lines_journal_entry_id"),
        "journal_lines",
        ["journal_entry_id"],
        unique=False,
    )

    # Expenses
    op.create_table(
        "expenses",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("business_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "expense_account_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column(
            "paid_from_account_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("vendor_name", sa.String(length=180), nullable=False),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("payment_method", invoice_payment_method, nullable=False),
        sa.Column("reference_number", sa.String(length=80), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("journal_entry_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["expense_account_id"], ["accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["journal_entry_id"], ["journal_entries.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["paid_from_account_id"], ["accounts.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_expenses_branch_id"), "expenses", ["branch_id"], unique=False
    )
    op.create_index(
        op.f("ix_expenses_business_id"), "expenses", ["business_id"], unique=False
    )
    op.create_index(
        op.f("ix_expenses_created_at"), "expenses", ["created_at"], unique=False
    )
    op.create_index(
        op.f("ix_expenses_expense_account_id"),
        "expenses",
        ["expense_account_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_expenses_expense_date"), "expenses", ["expense_date"], unique=False
    )
    op.create_index(
        op.f("ix_expenses_journal_entry_id"),
        "expenses",
        ["journal_entry_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_expenses_paid_from_account_id"),
        "expenses",
        ["paid_from_account_id"],
        unique=False,
    )

    # Backfill default Indian Chart of Accounts & current FY period for existing businesses
    op.execute(
        """
        INSERT INTO accounts (business_id, code, name, account_type, is_system, is_active)
        SELECT b.id, a.code, a.name, a.account_type::account_type, true, true
        FROM businesses b
        CROSS JOIN (
            VALUES
                ('1001', 'Cash in Hand', 'asset'),
                ('1002', 'Bank Account', 'asset'),
                ('1100', 'Accounts Receivable', 'asset'),
                ('1200', 'Inventory Asset', 'asset'),
                ('2001', 'Accounts Payable', 'liability'),
                ('2101', 'Output CGST', 'liability'),
                ('2102', 'Output SGST', 'liability'),
                ('2103', 'Output IGST', 'liability'),
                ('3001', 'Owner''s Equity', 'equity'),
                ('4001', 'Sales Revenue', 'revenue'),
                ('5001', 'Cost of Goods Sold', 'expense'),
                ('5002', 'Operating Expenses', 'expense')
        ) AS a(code, name, account_type)
        ON CONFLICT (business_id, code) DO NOTHING;
        """
    )
    op.execute(
        """
        INSERT INTO financial_periods (business_id, name, start_date, end_date, is_closed)
        SELECT b.id, 'FY 2026-27', DATE '2026-04-01', DATE '2027-03-31', false
        FROM businesses b
        ON CONFLICT (business_id, name) DO NOTHING;
        """
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_expenses_paid_from_account_id"), table_name="expenses")
    op.drop_index(op.f("ix_expenses_journal_entry_id"), table_name="expenses")
    op.drop_index(op.f("ix_expenses_expense_date"), table_name="expenses")
    op.drop_index(op.f("ix_expenses_expense_account_id"), table_name="expenses")
    op.drop_index(op.f("ix_expenses_created_at"), table_name="expenses")
    op.drop_index(op.f("ix_expenses_business_id"), table_name="expenses")
    op.drop_index(op.f("ix_expenses_branch_id"), table_name="expenses")
    op.drop_table("expenses")

    op.drop_index(op.f("ix_journal_lines_journal_entry_id"), table_name="journal_lines")
    op.drop_index(op.f("ix_journal_lines_account_id"), table_name="journal_lines")
    op.drop_table("journal_lines")

    op.drop_index(op.f("ix_journal_entries_entry_number"), table_name="journal_entries")
    op.drop_index(op.f("ix_journal_entries_entry_date"), table_name="journal_entries")
    op.drop_index(op.f("ix_journal_entries_created_at"), table_name="journal_entries")
    op.drop_index(op.f("ix_journal_entries_business_id"), table_name="journal_entries")
    op.drop_table("journal_entries")

    op.drop_index(
        op.f("ix_financial_periods_business_id"), table_name="financial_periods"
    )
    op.drop_table("financial_periods")

    op.drop_index(op.f("ix_accounts_code"), table_name="accounts")
    op.drop_index(op.f("ix_accounts_business_id"), table_name="accounts")
    op.drop_index(op.f("ix_accounts_account_type"), table_name="accounts")
    op.drop_table("accounts")

    op.drop_index(op.f("ix_debit_notes_supplier_id"), table_name="debit_notes")
    op.drop_index(op.f("ix_debit_notes_created_at"), table_name="debit_notes")
    op.drop_index(op.f("ix_debit_notes_business_id"), table_name="debit_notes")
    op.drop_table("debit_notes")

    op.drop_index(op.f("ix_credit_notes_invoice_id"), table_name="credit_notes")
    op.drop_index(op.f("ix_credit_notes_created_at"), table_name="credit_notes")
    op.drop_index(op.f("ix_credit_notes_business_id"), table_name="credit_notes")
    op.drop_table("credit_notes")

    op.drop_index(op.f("ix_payments_invoice_id"), table_name="payments")
    op.drop_index(op.f("ix_payments_customer_id"), table_name="payments")
    op.drop_index(op.f("ix_payments_created_at"), table_name="payments")
    op.drop_index(op.f("ix_payments_business_id"), table_name="payments")
    op.drop_table("payments")

    op.drop_index(op.f("ix_invoice_items_product_id"), table_name="invoice_items")
    op.drop_index(op.f("ix_invoice_items_invoice_id"), table_name="invoice_items")
    op.drop_table("invoice_items")

    op.drop_index(op.f("ix_invoices_status"), table_name="invoices")
    op.drop_index(op.f("ix_invoices_sale_id"), table_name="invoices")
    op.drop_index(op.f("ix_invoices_invoice_number"), table_name="invoices")
    op.drop_index(op.f("ix_invoices_customer_id"), table_name="invoices")
    op.drop_index(op.f("ix_invoices_business_id"), table_name="invoices")
    op.drop_index(op.f("ix_invoices_branch_id"), table_name="invoices")
    op.drop_table("invoices")

    op.drop_index(op.f("ix_products_hsn_sac"), table_name="products")
    op.drop_column("products", "hsn_sac")

    sa.Enum(name="journal_entry_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="account_type").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="invoice_payment_method").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="invoice_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="pricing_mode").drop(op.get_bind(), checkfirst=True)

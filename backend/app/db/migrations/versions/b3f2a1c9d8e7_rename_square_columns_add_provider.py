"""rename square columns and add provider field

Revision ID: b3f2a1c9d8e7
Revises: 964424f24a2e
Create Date: 2026-02-24 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3f2a1c9d8e7'
down_revision: Union[str, None] = '964424f24a2e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # -- merchants table --
    # Add provider column with default
    op.add_column('merchants', sa.Column('provider', sa.String(), server_default='square', nullable=False))
    # Rename square_* columns to provider_*
    op.alter_column('merchants', 'square_merchant_id', new_column_name='provider_merchant_id')
    op.alter_column('merchants', 'square_access_token', new_column_name='provider_access_token')
    op.alter_column('merchants', 'square_refresh_token', new_column_name='provider_refresh_token')
    # Drop old unique index and create composite unique constraint
    op.drop_index('ix_merchants_square_merchant_id', table_name='merchants')
    op.create_index('ix_merchants_provider_merchant_id', 'merchants', ['provider_merchant_id'], unique=False)
    op.create_unique_constraint('uq_merchants_provider_merchant', 'merchants', ['provider', 'provider_merchant_id'])

    # -- merchant_locations table --
    op.alter_column('merchant_locations', 'square_location_id', new_column_name='provider_location_id')
    op.drop_index('ix_merchant_locations_square_location_id', table_name='merchant_locations')
    op.create_index('ix_merchant_locations_provider_location_id', 'merchant_locations', ['provider_location_id'], unique=False)

    # -- terminal_devices table --
    op.alter_column('terminal_devices', 'square_device_id', new_column_name='provider_device_id')
    op.drop_index('ix_terminal_devices_square_device_id', table_name='terminal_devices')
    op.create_index('ix_terminal_devices_provider_device_id', 'terminal_devices', ['provider_device_id'], unique=False)

    # -- receipts table --
    op.add_column('receipts', sa.Column('provider', sa.String(), server_default='square', nullable=False))
    op.alter_column('receipts', 'square_payment_id', new_column_name='provider_payment_id')
    # Drop old unique index and create composite unique constraint
    op.drop_index('ix_receipts_square_payment_id', table_name='receipts')
    op.create_index('ix_receipts_provider_payment_id', 'receipts', ['provider_payment_id'], unique=False)
    op.create_unique_constraint('uq_receipts_provider_payment', 'receipts', ['provider', 'provider_payment_id'])


def downgrade() -> None:
    # -- receipts table --
    op.drop_constraint('uq_receipts_provider_payment', 'receipts', type_='unique')
    op.drop_index('ix_receipts_provider_payment_id', table_name='receipts')
    op.alter_column('receipts', 'provider_payment_id', new_column_name='square_payment_id')
    op.create_index('ix_receipts_square_payment_id', 'receipts', ['square_payment_id'], unique=True)
    op.drop_column('receipts', 'provider')

    # -- terminal_devices table --
    op.drop_index('ix_terminal_devices_provider_device_id', table_name='terminal_devices')
    op.alter_column('terminal_devices', 'provider_device_id', new_column_name='square_device_id')
    op.create_index('ix_terminal_devices_square_device_id', 'terminal_devices', ['square_device_id'], unique=False)

    # -- merchant_locations table --
    op.drop_index('ix_merchant_locations_provider_location_id', table_name='merchant_locations')
    op.alter_column('merchant_locations', 'provider_location_id', new_column_name='square_location_id')
    op.create_index('ix_merchant_locations_square_location_id', 'merchant_locations', ['square_location_id'], unique=False)

    # -- merchants table --
    op.drop_constraint('uq_merchants_provider_merchant', 'merchants', type_='unique')
    op.drop_index('ix_merchants_provider_merchant_id', table_name='merchants')
    op.alter_column('merchants', 'provider_merchant_id', new_column_name='square_merchant_id')
    op.alter_column('merchants', 'provider_access_token', new_column_name='square_access_token')
    op.alter_column('merchants', 'provider_refresh_token', new_column_name='square_refresh_token')
    op.create_index('ix_merchants_square_merchant_id', 'merchants', ['square_merchant_id'], unique=True)
    op.drop_column('merchants', 'provider')

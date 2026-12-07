"""Add exame table and link to venda

Revision ID: 4b2c93d2f47a
Revises: 0001_initial
Create Date: 2026-12-07 15:26:09.477029
"""
from alembic import op
import sqlalchemy as sa


revision = '4b2c93d2f47a'
down_revision = '0001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'exames',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('paciente', sa.String(length=150), nullable=True),
        sa.Column('tensao_arterial', sa.String(length=20), nullable=True),
        sa.Column('glicose', sa.Float(), nullable=True),
        sa.Column('tdr_malaria', sa.String(length=20), nullable=True),
        sa.Column('valor', sa.Float(), nullable=True),
        sa.Column('venda_id', sa.Integer(), nullable=True, index=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['venda_id'], ['vendas.id'], ),
    )


def downgrade() -> None:
    op.drop_table('exames')

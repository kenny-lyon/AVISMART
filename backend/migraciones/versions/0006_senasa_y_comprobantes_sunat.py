"""senasa y sunat: registro senasa de la granja, ruc de la empresa y comprobantes

Revisión: 0006
Anterior: 0005
Fecha: 2026-12-07 09:05:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Idempotente: una base anterior a Alembic se completa con el modelo actual antes de llegar aquí.
    insp = sa.inspect(op.get_bind())
    if 'ruc' not in {c["name"] for c in insp.get_columns('organizaciones')}:
        with op.batch_alter_table('organizaciones', schema=None) as batch_op:
            batch_op.add_column(sa.Column('ruc', sa.String(length=11), nullable=True))
    if 'registro_senasa' not in {c["name"] for c in insp.get_columns('granjas')}:
        with op.batch_alter_table('granjas', schema=None) as batch_op:
            batch_op.add_column(sa.Column('registro_senasa', sa.String(length=40), nullable=True))

    if 'comprobantes' not in insp.get_table_names():
        op.create_table('comprobantes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('organizacion_id', sa.Integer(), nullable=False),
        sa.Column('origen', sa.String(length=12), nullable=False),
        sa.Column('origen_id', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.String(length=2), nullable=False),
        sa.Column('serie', sa.String(length=4), nullable=False),
        sa.Column('numero', sa.String(length=8), nullable=False),
        sa.Column('fecha_emision', sa.Date(), nullable=False),
        sa.Column('doc_tipo', sa.String(length=1), nullable=False),
        sa.Column('doc_numero', sa.String(length=11), nullable=False),
        sa.Column('razon_social', sa.String(length=160), nullable=False),
        sa.Column('igv', sa.String(length=10), nullable=False),
        sa.Column('usuario_id', sa.Integer(), nullable=False),
        sa.Column('creado_en', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['organizacion_id'], ['organizaciones.id'], ),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('origen', 'origen_id', name='uq_comprobantes_origen')
        )
    indices = {i["name"] for i in insp.get_indexes('comprobantes')} if 'comprobantes' in insp.get_table_names() else set()
    if 'ix_comprobantes_organizacion_id' not in indices:
        with op.batch_alter_table('comprobantes', schema=None) as batch_op:
            batch_op.create_index('ix_comprobantes_organizacion_id', ['organizacion_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('comprobantes', schema=None) as batch_op:
        batch_op.drop_index('ix_comprobantes_organizacion_id')
    op.drop_table('comprobantes')
    with op.batch_alter_table('granjas', schema=None) as batch_op:
        batch_op.drop_column('registro_senasa')
    with op.batch_alter_table('organizaciones', schema=None) as batch_op:
        batch_op.drop_column('ruc')

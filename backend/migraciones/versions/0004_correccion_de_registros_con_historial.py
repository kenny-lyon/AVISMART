"""correccion de registros con historial

Revisión: 0004
Anterior: 0003
Fecha: 2026-12-07 07:07:56.863119
"""
from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Una base anterior a Alembic se completa con el modelo actual antes de llegar aquí (db.preparar_base): puede
    # tener ya la tabla o la columna. Por eso se crea solo lo que falta.
    insp = sa.inspect(op.get_bind())
    if 'correcciones_registro' not in insp.get_table_names():
        op.create_table('correcciones_registro',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('registro_id', sa.Integer(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=False),
        sa.Column('usuario_id', sa.Integer(), nullable=False),
        sa.Column('creada_en', sa.DateTime(), nullable=False),
        sa.Column('cambios', sa.Text(), nullable=False),
        sa.Column('motivo', sa.Text(), nullable=False),
        sa.Column('fuera_de_plazo', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['lote_id'], ['lotes.id'], ),
        sa.ForeignKeyConstraint(['registro_id'], ['registros_diarios.id'], ),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
    indices = {i["name"] for i in insp.get_indexes('correcciones_registro')} if 'correcciones_registro' in insp.get_table_names() else set()
    with op.batch_alter_table('correcciones_registro', schema=None) as batch_op:
        if 'ix_correcciones_registro_lote_id' not in indices:
            batch_op.create_index('ix_correcciones_registro_lote_id', ['lote_id'], unique=False)
        if 'ix_correcciones_registro_registro_id' not in indices:
            batch_op.create_index('ix_correcciones_registro_registro_id', ['registro_id'], unique=False)

    if 'creado_en' not in {c["name"] for c in insp.get_columns('registros_diarios')}:
        with op.batch_alter_table('registros_diarios', schema=None) as batch_op:
            batch_op.add_column(sa.Column('creado_en', sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('registros_diarios', schema=None) as batch_op:
        batch_op.drop_column('creado_en')

    with op.batch_alter_table('correcciones_registro', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_correcciones_registro_registro_id'))
        batch_op.drop_index(batch_op.f('ix_correcciones_registro_lote_id'))

    op.drop_table('correcciones_registro')

"""causa de las bajas: envio al veterinario y confirmacion

Revisión: 0005
Anterior: 0004
Fecha: 2026-12-07 08:10:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

COLUMNAS = [
    ('metodo', sa.String(length=20), "'FOTOS'"),
    ('estado_causa', sa.String(length=12), "'CONFIRMADA'"),
    ('causa_confirmada', sa.String(length=80), None),
    ('confirmacion', sa.Text(), "''"),
    ('confirmada_en', sa.DateTime(), None),
    ('confirmada_por', sa.Integer(), None),
    ('muestra_id', sa.Integer(), None),
    ('visita_id', sa.Integer(), None),
]


def upgrade() -> None:
    # Idempotente: una base anterior a Alembic se completa con el modelo actual antes de llegar aquí.
    insp = sa.inspect(op.get_bind())
    if 'envios_bajas' not in insp.get_table_names():
        op.create_table('envios_bajas',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('registro_id', sa.Integer(), nullable=False),
        sa.Column('lote_id', sa.Integer(), nullable=False),
        sa.Column('usuario_id', sa.Integer(), nullable=False),
        sa.Column('signos', sa.Text(), nullable=False),
        sa.Column('observacion', sa.Text(), nullable=False),
        sa.Column('enviado_en', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['lote_id'], ['lotes.id'], ),
        sa.ForeignKeyConstraint(['registro_id'], ['registros_diarios.id'], ),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
    indices = {i["name"] for i in insp.get_indexes('envios_bajas')} if 'envios_bajas' in insp.get_table_names() else set()
    with op.batch_alter_table('envios_bajas', schema=None) as batch_op:
        if 'ix_envios_bajas_lote_id' not in indices:
            batch_op.create_index('ix_envios_bajas_lote_id', ['lote_id'], unique=False)
        if 'ix_envios_bajas_registro_id' not in indices:
            batch_op.create_index('ix_envios_bajas_registro_id', ['registro_id'], unique=True)

    existentes = {c["name"] for c in insp.get_columns('revisiones_bajas')}
    faltan = [(n, t, d) for n, t, d in COLUMNAS if n not in existentes]
    if faltan:
        with op.batch_alter_table('revisiones_bajas', schema=None) as batch_op:
            for nombre, tipo, defecto in faltan:
                batch_op.add_column(sa.Column(nombre, tipo, nullable=defecto is None,
                                              server_default=sa.text(defecto) if defecto else None))
        # Las revisiones anteriores: «Requiere visita» queda probable hasta el informe de la visita (unida por lote,
        # fecha y motivo); las demás, confirmadas por las fotos con la causa que se puso.
        op.execute("""
            UPDATE revisiones_bajas SET metodo = 'VISITA', estado_causa = 'PROBABLE',
              visita_id = (SELECT v.id FROM visitas_tecnicas v WHERE v.lote_id = revisiones_bajas.lote_id
                           AND v.fecha = revisiones_bajas.fecha_visita AND v.motivo = 'BAJAS' ORDER BY v.id LIMIT 1)
            WHERE dictamen = 'VISITA'
        """)
        op.execute("""
            UPDATE revisiones_bajas SET causa_confirmada = causa, confirmada_en = creada_en, confirmada_por = veterinario_id
            WHERE dictamen != 'VISITA' AND causa_confirmada IS NULL
        """)


def downgrade() -> None:
    with op.batch_alter_table('revisiones_bajas', schema=None) as batch_op:
        for nombre, _, _ in reversed(COLUMNAS):
            batch_op.drop_column(nombre)
    with op.batch_alter_table('envios_bajas', schema=None) as batch_op:
        batch_op.drop_index('ix_envios_bajas_registro_id')
        batch_op.drop_index('ix_envios_bajas_lote_id')
    op.drop_table('envios_bajas')

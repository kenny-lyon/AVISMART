"""bodega de alimento y gastos del lote

Revisión: 0002
Anterior: 0001
Fecha: 2026-12-06 09:41:07.511746
"""
from datetime import datetime

from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Una base anterior a Alembic se completa con el modelo actual antes de llegar aquí (db.preparar_base): puede
    # tener ya las tablas y columnas nuevas. Por eso cada paso revisa si hace falta.
    insp = sa.inspect(op.get_bind())
    tablas = set(insp.get_table_names())
    columnas = lambda tabla: {c["name"] for c in insp.get_columns(tabla)}  # noqa: E731
    if "bodegas" not in tablas:
        _crear_tablas()
    if "bodega_id" not in columnas("galpones"):
        with op.batch_alter_table('galpones', schema=None) as batch_op:
            batch_op.add_column(sa.Column('bodega_id', sa.Integer(), nullable=True))
            batch_op.create_foreign_key('fk_galpones_bodega_id', 'bodegas', ['bodega_id'], ['id'])
    if "bodega_id" not in columnas("registros_diarios"):
        with op.batch_alter_table('registros_diarios', schema=None) as batch_op:
            batch_op.add_column(sa.Column('bodega_id', sa.Integer(), nullable=True))
            batch_op.add_column(sa.Column('alimento_sacos', sa.Float(), nullable=True))
            batch_op.create_index(batch_op.f('ix_registros_diarios_bodega_id'), ['bodega_id'], unique=False)
            batch_op.create_foreign_key('fk_registros_diarios_bodega_id', 'bodegas', ['bodega_id'], ['id'])

    hay_entregas = "entregas_alimento" in tablas
    _pasar_entregas_a_bodegas(hay_entregas)
    if hay_entregas:
        with op.batch_alter_table('entregas_alimento', schema=None) as batch_op:
            batch_op.drop_index('ix_entregas_alimento_lote_id')
        op.drop_table('entregas_alimento')


def _crear_tablas() -> None:
    op.create_table('bodegas',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('granja_id', sa.Integer(), nullable=False),
    sa.Column('nombre', sa.String(length=80), nullable=False),
    sa.Column('tipo', sa.String(length=10), nullable=False),
    sa.Column('kg_por_saco', sa.Float(), nullable=False),
    sa.Column('capacidad_kg', sa.Float(), nullable=True),
    sa.Column('activa', sa.Integer(), nullable=False),
    sa.Column('creada_en', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['granja_id'], ['granjas.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('bodegas', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_bodegas_granja_id'), ['granja_id'], unique=False)

    op.create_table('movimientos_bodega',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('bodega_id', sa.Integer(), nullable=False),
    sa.Column('tipo', sa.String(length=10), nullable=False),
    sa.Column('fecha', sa.Date(), nullable=False),
    sa.Column('fase', sa.String(length=30), nullable=False),
    sa.Column('kg', sa.Float(), nullable=False),
    sa.Column('sacos', sa.Float(), nullable=True),
    sa.Column('costo_total', sa.Float(), nullable=True),
    sa.Column('proveedor', sa.String(length=120), nullable=False),
    sa.Column('guia', sa.String(length=40), nullable=False),
    sa.Column('detalle', sa.String(length=300), nullable=False),
    sa.Column('usuario_id', sa.Integer(), nullable=False),
    sa.Column('creada_en', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['bodega_id'], ['bodegas.id'], ),
    sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('movimientos_bodega', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_movimientos_bodega_bodega_id'), ['bodega_id'], unique=False)

    op.create_table('gastos_lote',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('lote_id', sa.Integer(), nullable=False),
    sa.Column('fecha', sa.Date(), nullable=False),
    sa.Column('categoria', sa.String(length=20), nullable=False),
    sa.Column('monto', sa.Float(), nullable=False),
    sa.Column('detalle', sa.String(length=200), nullable=False),
    sa.Column('usuario_id', sa.Integer(), nullable=False),
    sa.Column('creada_en', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['lote_id'], ['lotes.id'], ),
    sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('gastos_lote', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_gastos_lote_lote_id'), ['lote_id'], unique=False)


def _pasar_entregas_a_bodegas(hay_entregas: bool) -> None:
    """Cada granja sin bodega recibe su «Almacén de sacos». Las entregas que se anotaban por lote pasan a ser ingresos
    de esa bodega (menos los «sobrantes», que eran alimento ya contado en el lote anterior) y los registros diarios
    quedan sacando de ella."""
    conn = op.get_bind()
    ahora = datetime.now()
    sin_bodega = "SELECT id FROM granjas WHERE id NOT IN (SELECT granja_id FROM bodegas) ORDER BY id"
    for (granja_id,) in conn.execute(sa.text(sin_bodega)).fetchall():
        conn.execute(
            sa.text("INSERT INTO bodegas (granja_id, nombre, tipo, kg_por_saco, capacidad_kg, activa, creada_en) "
                    "VALUES (:g, 'Almacén de sacos', 'SACOS', 50, NULL, 1, :t)"),
            {"g": granja_id, "t": ahora},
        )
        bodega_id = conn.execute(sa.text("SELECT max(id) FROM bodegas WHERE granja_id = :g"), {"g": granja_id}).scalar()
        lotes = "SELECT l.id FROM lotes l JOIN galpones gp ON gp.id = l.galpon_id WHERE gp.granja_id = :g"
        if hay_entregas:
            conn.execute(
                sa.text("INSERT INTO movimientos_bodega (bodega_id, tipo, fecha, fase, kg, sacos, costo_total, proveedor, guia, detalle, usuario_id, creada_en) "
                        "SELECT :b, 'INGRESO', fecha, fase, kg, NULL, costo_total, proveedor, guia, '', usuario_id, creada_en "
                        f"FROM entregas_alimento WHERE lote_id IN ({lotes}) AND guia NOT LIKE 'SOBRANTE-%'"),
                {"b": bodega_id, "g": granja_id},
            )
        conn.execute(sa.text(f"UPDATE registros_diarios SET bodega_id = :b WHERE bodega_id IS NULL AND lote_id IN ({lotes})"),
                     {"b": bodega_id, "g": granja_id})


def downgrade() -> None:
    # ### commands auto generated by Alembic - please adjust! ###
    # Los ingresos a las bodegas no vuelven a ser entregas por lote: la tabla antigua se recrea vacía.
    with op.batch_alter_table('registros_diarios', schema=None) as batch_op:
        batch_op.drop_constraint('fk_registros_diarios_bodega_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_registros_diarios_bodega_id'))
        batch_op.drop_column('alimento_sacos')
        batch_op.drop_column('bodega_id')

    with op.batch_alter_table('galpones', schema=None) as batch_op:
        batch_op.drop_constraint('fk_galpones_bodega_id', type_='foreignkey')
        batch_op.drop_column('bodega_id')

    op.create_table('entregas_alimento',
    sa.Column('id', sa.INTEGER(), nullable=False),
    sa.Column('lote_id', sa.INTEGER(), nullable=False),
    sa.Column('fecha', sa.DATE(), nullable=False),
    sa.Column('fase', sa.VARCHAR(length=30), nullable=False),
    sa.Column('kg', sa.FLOAT(), nullable=False),
    sa.Column('costo_total', sa.FLOAT(), nullable=True),
    sa.Column('proveedor', sa.VARCHAR(length=120), nullable=False),
    sa.Column('guia', sa.VARCHAR(length=40), nullable=False),
    sa.Column('usuario_id', sa.INTEGER(), nullable=False),
    sa.Column('creada_en', sa.DATETIME(), nullable=False),
    sa.ForeignKeyConstraint(['lote_id'], ['lotes.id'], ),
    sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('entregas_alimento', schema=None) as batch_op:
        batch_op.create_index('ix_entregas_alimento_lote_id', ['lote_id'], unique=False)

    with op.batch_alter_table('gastos_lote', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_gastos_lote_lote_id'))

    op.drop_table('gastos_lote')
    with op.batch_alter_table('movimientos_bodega', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_movimientos_bodega_bodega_id'))

    op.drop_table('movimientos_bodega')
    with op.batch_alter_table('bodegas', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_bodegas_granja_id'))

    op.drop_table('bodegas')
    # ### end Alembic commands ###

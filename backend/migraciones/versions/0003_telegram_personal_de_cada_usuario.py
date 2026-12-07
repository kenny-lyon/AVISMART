"""telegram personal de cada usuario

Revisión: 0003
Anterior: 0002
Fecha: 2026-12-06 11:18:51.405850
"""
from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

COLUMNAS = (
    ('telegram_chat_id', sa.String(length=40)),
    ('telegram_vinculado_en', sa.DateTime()),
    ('telegram_codigo', sa.String(length=20)),
    ('telegram_codigo_expira', sa.DateTime()),
    ('telegram_estado', sa.Text()),
)


def upgrade() -> None:
    # Una base anterior a Alembic se completa con el modelo actual antes de llegar aquí (db.preparar_base): puede
    # tener ya las columnas nuevas. Por eso se agregan solo las que faltan.
    insp = sa.inspect(op.get_bind())
    existentes = {c["name"] for c in insp.get_columns("usuarios")}
    indices = {i["name"] for i in insp.get_indexes("usuarios")}
    faltan = [(nombre, tipo) for nombre, tipo in COLUMNAS if nombre not in existentes]
    if not faltan and 'ix_usuarios_telegram_chat_id' in indices:
        return
    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        for nombre, tipo in faltan:
            batch_op.add_column(sa.Column(nombre, tipo, nullable=True))
        if 'ix_usuarios_telegram_chat_id' not in indices:
            batch_op.create_index('ix_usuarios_telegram_chat_id', ['telegram_chat_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.drop_index('ix_usuarios_telegram_chat_id')
        for nombre, _ in reversed(COLUMNAS):
            batch_op.drop_column(nombre)

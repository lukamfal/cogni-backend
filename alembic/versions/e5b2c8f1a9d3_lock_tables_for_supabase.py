"""lock tables for supabase (row level security)

O Supabase publica as tabelas do schema "public" numa API própria (a Data API),
que qualquer pessoa com a chave "anon" do projeto consegue chamar. O CogniMente
não usa essa API: só o backend fala com o banco, com o usuário dono das tabelas.

Por isso esta migração:
- liga o RLS (Row Level Security) em todas as tabelas, sem nenhuma regra de
  acesso. Sem regra, a Data API não lê nem grava nada;
- tira as permissões dos papéis "anon" e "authenticated" do Supabase.

O backend continua funcionando igual: o dono da tabela não passa pelo RLS.
No Postgres do Docker os papéis do Supabase não existem, e essa parte é pulada.

Revision ID: e5b2c8f1a9d3
Revises: d4a8e1c6f2b3
Create Date: 2026-12-07 14:00:00

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'e5b2c8f1a9d3'
down_revision: Union[str, None] = 'd4a8e1c6f2b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


LOCK_ALL = """
DO $$
DECLARE
    t text;
    r text;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
    END LOOP;

    FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM %I', r);
            EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM %I', r);
            EXECUTE format('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM %I', r);
            -- Tabelas criadas depois (próximas migrações) também nascem fechadas.
            EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM %I', r);
            EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM %I', r);
            EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM %I', r);
        END IF;
    END LOOP;
END
$$;
"""


def upgrade() -> None:
    op.execute(LOCK_ALL)


def downgrade() -> None:
    # Desligar o RLS deixaria os dados abertos na Data API do Supabase. Não desfaz.
    pass

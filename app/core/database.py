from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from app.core.config import settings

# Postgres do Docker (desenvolvimento) ou do Supabase (site publicado).
# settings.database_url já liga o SSL quando o banco é do Supabase.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,   # testa a conexão antes de usar: o Supabase fecha conexões paradas
    pool_recycle=300,     # renova as conexões a cada 5 minutos
    pool_size=5,
    max_overflow=5,       # o plano grátis do Supabase aceita poucas conexões ao mesmo tempo
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

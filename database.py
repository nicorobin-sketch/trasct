import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Por padrão usa um arquivo SQLite local (funciona sem nenhuma configuração extra).
# Para persistência garantida em produção (recomendado), defina a variável de
# ambiente DATABASE_URL apontando para um banco Postgres gratuito (ex: Supabase/Neon).
# Exemplo: postgresql://usuario:senha@host:5432/banco
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./data/sistema.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

"""Configuración de base de datos SQLite con SQLAlchemy."""

import os
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_URL = f"sqlite:///{(BASE_DIR / 'computegrid.db').as_posix()}"
SQLALCHEMY_DATABASE_URL = os.getenv("COMPUTEGRID_DATABASE_URL", DEFAULT_DB_URL)

connect_args = (
    {"check_same_thread": False}
    if SQLALCHEMY_DATABASE_URL.startswith("sqlite")
    else {}
)

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_schema_migrations() -> None:
    """Crea tablas faltantes y aplica migraciones ligeras en SQLite."""
    Base.metadata.create_all(bind=engine)
    if SQLALCHEMY_DATABASE_URL.startswith("sqlite"):
        with engine.begin() as conn:
            cols = conn.execute(text("PRAGMA table_info(machines)")).fetchall()
            col_names = {row[1] for row in cols}
            if "total_earnings" not in col_names:
                conn.execute(
                    text("ALTER TABLE machines ADD COLUMN total_earnings FLOAT NOT NULL DEFAULT 0.0")
                )


def get_db() -> Generator[Session, None, None]:
    """Provee una sesión transaccional de SQLAlchemy por petición."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

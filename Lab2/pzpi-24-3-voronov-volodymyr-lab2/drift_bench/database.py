"""Конфігурація підключення до БД та керування сесіями SQLAlchemy."""

import os
from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DEFAULT_DATABASE_URL = "sqlite:///./drift_bench.db"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


class Base(DeclarativeBase):
    """Базовий клас для всіх ORM-моделей проєкту."""


def _enable_sqlite_foreign_keys(
    dbapi_connection: Any, _connection_record: Any
) -> None:
    """Вмикає зовнішні ключі для кожного нового підключення SQLite."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def create_db_engine(database_url: str, **kwargs: Any) -> Engine:
    """Створює рушій SQLAlchemy для PostgreSQL та SQLite."""
    connect_args = kwargs.pop("connect_args", {})
    if database_url.startswith("sqlite"):
        connect_args.setdefault("check_same_thread", False)

    db_engine = create_engine(database_url, connect_args=connect_args, **kwargs)
    if database_url.startswith("sqlite"):
        event.listen(db_engine, "connect", _enable_sqlite_foreign_keys)
    return db_engine


engine = create_db_engine(DATABASE_URL)
SessionLocal: sessionmaker[Session] = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def initialize_database(db_engine: Engine = engine) -> None:
    """Create missing tables and apply small additive schema upgrades."""
    Base.metadata.create_all(bind=db_engine)
    with db_engine.begin() as connection:
        inspector = inspect(connection)
        if "drift_analyses" not in inspector.get_table_names():
            return
        columns = {
            column["name"] for column in inspector.get_columns("drift_analyses")
        }
        if "mean_abs_error_m" not in columns:
            connection.execute(
                text("ALTER TABLE drift_analyses ADD COLUMN mean_abs_error_m FLOAT")
            )


def get_db() -> Generator[Session, None, None]:
    """Надає ізольовану сесію БД на час обробки HTTP-запиту."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
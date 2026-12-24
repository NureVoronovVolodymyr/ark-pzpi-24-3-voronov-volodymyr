import pytest
from sqlalchemy import inspect, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database
import models
from scripts import bootstrap_admin
from utils.security import verify_password


class StubSession:
    def __init__(self) -> None:
        self.rolled_back = False
        self.closed = False

    def rollback(self) -> None:
        self.rolled_back = True

    def close(self) -> None:
        self.closed = True


def test_get_db_rolls_back_and_closes_after_exception(
    monkeypatch: pytest.MonkeyPatch,
):
    session = StubSession()
    monkeypatch.setattr(database, "SessionLocal", lambda: session)
    db_generator = database.get_db()

    assert next(db_generator) is session
    with pytest.raises(RuntimeError, match="request failed"):
        db_generator.throw(RuntimeError("request failed"))

    assert session.rolled_back
    assert session.closed


def test_initialize_database_adds_mean_error_to_existing_schema():
    engine = database.create_db_engine(
        "sqlite:///:memory:",
        poolclass=StaticPool,
    )
    with engine.begin() as connection:
        connection.exec_driver_sql(
            """
            CREATE TABLE drift_analyses (
                id INTEGER PRIMARY KEY,
                session_id INTEGER NOT NULL UNIQUE,
                max_drift_m FLOAT NOT NULL,
                rms_error_m FLOAT NOT NULL,
                total_distance_m FLOAT NOT NULL,
                calculated_at DATETIME NOT NULL
            )
            """
        )

    database.initialize_database(engine)

    columns = {
        column["name"] for column in inspect(engine).get_columns("drift_analyses")
    }
    assert "mean_abs_error_m" in columns
    engine.dispose()


def test_bootstrap_admin_creates_only_a_hashed_admin_account(
    monkeypatch: pytest.MonkeyPatch,
):
    engine = database.create_db_engine(
        "sqlite:///:memory:",
        poolclass=StaticPool,
    )
    models.Base.metadata.create_all(bind=engine)
    test_session_factory = sessionmaker(bind=engine, autoflush=False)
    prompt_values = iter(["root@driftbench.ua", "Test Administrator"])
    password_values = iter(["SecureTestPass123", "SecureTestPass123"])

    def input_value(_prompt: str) -> str:
        return next(prompt_values)

    def password_value(_prompt: str | None = None) -> str:
        return next(password_values)

    monkeypatch.setattr(bootstrap_admin, "initialize_database", lambda: None)
    monkeypatch.setattr(bootstrap_admin, "SessionLocal", test_session_factory)
    monkeypatch.setattr("builtins.input", input_value)
    monkeypatch.setattr(bootstrap_admin, "getpass", password_value)

    bootstrap_admin.main()

    with test_session_factory() as db:
        user = db.scalars(select(models.User)).one()
        role = db.get(models.Role, user.role_id)
        assert role is not None
        assert role.name == "sys_admin"
        assert verify_password("SecureTestPass123", user.password_hash)
        assert db.scalars(select(models.Bench)).first() is None
    engine.dispose()

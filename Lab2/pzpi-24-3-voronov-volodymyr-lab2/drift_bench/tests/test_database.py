import pytest
from sqlalchemy import inspect
from sqlalchemy.pool import StaticPool

import database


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

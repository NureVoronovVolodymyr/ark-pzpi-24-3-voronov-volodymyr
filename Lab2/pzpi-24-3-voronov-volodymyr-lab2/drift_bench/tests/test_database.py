import pytest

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

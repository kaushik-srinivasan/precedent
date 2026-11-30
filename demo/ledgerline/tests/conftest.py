import pytest

from ledgerline import clock, config, db


@pytest.fixture(autouse=True)
def fresh_state():
    config.override("LEDGERLINE_DB", ":memory:")
    db.reset()
    yield
    clock.freeze(None)
    db.reset()

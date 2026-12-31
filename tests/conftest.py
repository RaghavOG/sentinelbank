import pytest

from sentinelbank.seed import seed


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "bank.db"
    seed(path)
    return str(path)

import pytest

from app.pipeline import Checker


@pytest.fixture(scope="session")
def checker():
    return Checker()

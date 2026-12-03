import pytest

from app import config


@pytest.fixture(autouse=True)
def no_real_database(monkeypatch):
    """Testler .env'deki gerçek veritabanına inceleme kaydı yazmasın."""
    monkeypatch.setattr(config, "POSTGRES_USER", "")

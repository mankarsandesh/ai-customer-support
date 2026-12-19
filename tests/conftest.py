import pytest

from app.config import get_settings


@pytest.fixture(autouse=True)
def _settings(monkeypatch):
    """Isolate tests from a developer's .env."""
    for key in ("SEND_REPLIES", "DASHBOARD_PASSWORD", "DASHBOARD_USERNAME"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.chdir(__import__("pathlib").Path(__file__).parent)  # no .env here
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()

from app.config import Settings


def test_debug_release_env_value_means_debug_disabled(monkeypatch):
    monkeypatch.setenv("DEBUG", "release")

    settings = Settings()

    assert settings.DEBUG is False

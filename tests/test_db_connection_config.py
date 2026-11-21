import pytest

from db_connection import get_database_settings


def test_database_settings_require_credentials(monkeypatch):
    monkeypatch.delenv("DB_USER", raising=False)
    monkeypatch.delenv("DB_PASSWORD", raising=False)
    with pytest.raises(ValueError, match="DB_USER is missing"):
        get_database_settings()


def test_database_settings_parse_environment(monkeypatch):
    monkeypatch.setenv("DB_USER", "supply_user")
    monkeypatch.setenv("DB_PASSWORD", "test-secret")
    monkeypatch.setenv("DB_HOST", "localhost")
    monkeypatch.setenv("DB_PORT", "3307")
    monkeypatch.setenv("DB_NAME", "supplyshield_test")

    settings = get_database_settings()

    assert settings["user"] == "supply_user"
    assert settings["password"] == "test-secret"
    assert settings["host"] == "localhost"
    assert settings["port"] == 3307
    assert settings["database"] == "supplyshield_test"


def test_database_settings_reject_invalid_port(monkeypatch):
    monkeypatch.setenv("DB_USER", "supply_user")
    monkeypatch.setenv("DB_PASSWORD", "test-secret")
    monkeypatch.setenv("DB_PORT", "not-a-port")
    with pytest.raises(ValueError, match="DB_PORT must be a valid integer"):
        get_database_settings()

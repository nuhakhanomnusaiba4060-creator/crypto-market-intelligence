"""Tests for application settings."""

import os
import subprocess
import sys

import pytest

from config.settings import load_settings

def test_default_settings():
    settings = load_settings()
    assert settings.app_name == "Crypto Market Intelligence"
    assert settings.environment in {
        "development", "testing", "production"
    }
    assert settings.timezone == "Asia/Dhaka"
    assert settings.log_level == "INFO"
    assert settings.debug is False

def test_environment_overrides(monkeypatch):
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("APP_TIMEZONE", "UTC")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("DEBUG", "true")

    settings = load_settings()

    assert settings.environment == "testing"
    assert settings.timezone == "UTC"
    assert settings.log_level == "DEBUG"
    assert settings.debug is True

def test_invalid_environment(monkeypatch):
    monkeypatch.setenv("APP_ENV", "invalid")

    with pytest.raises(ValueError):
        load_settings()

def test_invalid_log_level(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "INVALID")

    with pytest.raises(ValueError):
        load_settings()

def test_invalid_boolean(monkeypatch):
    monkeypatch.setenv("DEBUG", "maybe")

    with pytest.raises(ValueError):
        load_settings()

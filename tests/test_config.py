"""Smoke and contract tests for package layout and central configuration."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from tpw import config


@pytest.mark.parametrize(
    "module_name",
    [
        "tpw",
        "tpw.config",
        "tpw.ingest",
        "tpw.process",
        "tpw.model",
        "tpw.rules",
        "tpw.api",
        "tpw.bot",
        "tpw.db",
    ],
)
def test_package_layout_imports(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert module is not None


def test_frozen_baseline_constants_match_prd_p4() -> None:
    assert config.CONFLUENCE_BBOX == (44.475, 33.190, 44.540, 33.255)
    assert config.CONFLUENCE_OUT_SHAPE == (300, 300)
    assert config.BASELINE_NDWI_THRESHOLD == 0.02
    assert config.BASELINE_MIN_WATER_PX == 20
    assert config.BASELINE_GLINT_MAX_BRIGHTNESS == 2200.0
    assert config.BASELINE_MEDIAN_RATIO == 0.985
    assert config.BASELINE_MAD_RATIO == 0.105
    assert config.BASELINE_RZ_ALERT_THRESHOLD == 1.5


def test_timezones_and_eta_table_match_spec() -> None:
    assert config.TIMEZONE_STORAGE == "UTC"
    assert config.TIMEZONE_DISPLAY == "Asia/Baghdad"
    assert [row.station_en for row in config.DOWNSTREAM_ETA_TABLE] == [
        "Suwaira",
        "Aziziyah",
        "Zubaydiyah",
        "Numaniyah",
        "Kut",
    ]
    for row in config.DOWNSTREAM_ETA_TABLE:
        assert row.min_hours < row.max_hours


def test_settings_loads_defaults_and_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TPW_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("TPW_HTTP_TIMEOUT_SECONDS", "15")
    monkeypatch.setenv("TPW_DATA_DIR", "custom_data")

    settings = config.Settings(_env_file=None)
    assert settings.log_level == "DEBUG"
    assert settings.http_timeout_seconds == 15.0
    assert settings.data_dir == Path("custom_data")
    assert settings.database_url == "sqlite:///data/tpw.db"

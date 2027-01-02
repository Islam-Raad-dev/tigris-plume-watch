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
        "tpw.db",
        "tpw.pipeline",
    ],
)
def test_package_layout_imports(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert module is not None


def test_telegram_bot_package_and_settings_removed() -> None:
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("tpw.bot")
    settings = config.Settings(_env_file=None)
    assert not hasattr(settings, "telegram_bot_token")
    assert not hasattr(settings, "telegram_operator_chat_id")


def test_frozen_baseline_constants_match_prd_p4() -> None:
    assert config.CONFLUENCE_BBOX == (44.475, 33.190, 44.540, 33.255)
    assert config.CONFLUENCE_OUT_SHAPE == (300, 300)
    assert config.BASELINE_NDWI_THRESHOLD == 0.02
    assert config.BASELINE_MIN_WATER_PX == 20
    assert config.BASELINE_GLINT_MAX_BRIGHTNESS == 2200.0
    assert config.BASELINE_MEDIAN_RATIO == 0.985
    assert config.BASELINE_MAD_RATIO == 0.105
    assert config.BASELINE_RZ_ALERT_THRESHOLD == 1.5


def test_gate_g1_and_model_constants_match_adr009() -> None:
    assert config.G1_B0_MAX_NON_EVENT_EPISODES == 21
    assert config.G1_ML_MAX_NON_EVENT_EPISODES == 14
    assert config.G1_ML_MIN_WIDE_DETECTED == 16
    assert config.G1_ML_MAX_INVALID_ALERTS == 0
    assert config.G1_ML_MIN_VALID_SCENES == 861
    assert config.MODEL_N_ESTIMATORS == 300
    assert config.MODEL_RANDOM_STATE == 42
    assert config.MODEL_CONTAMINATION_Q == 0.03
    assert config.MODEL_MIN_DARKENING_RZ == 1.5
    assert config.CHECK_NOW_MIN_PLUME_WIDTH == 0.50
    assert config.RAIN_GATES_IMAGE_ALERTS_DEFAULT is False
    assert config.RAIN_MIN_VALID_FRACTION == 0.80
    assert config.RAIN_MAX_STALE_DAYS == 2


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
    monkeypatch.setenv("TPW_PREVIEW_CACHE_DIR", "custom_previews")

    settings = config.Settings(_env_file=None)
    assert settings.log_level == "DEBUG"
    assert settings.http_timeout_seconds == 15.0
    assert settings.data_dir == Path("custom_data")
    assert settings.preview_cache_dir == Path("custom_previews")
    assert settings.database_url == "sqlite:///data/tpw.db"
    assert config.PREVIEW_RESOLUTION_M == 10
    assert config.PREVIEW_OUT_SHAPE == (718, 609)
    assert config.PREVIEW_BANDS == ("red", "green", "blue")
    assert config.PREVIEW_CACHE_MAX_BYTES_DEFAULT == 100 * 1024 * 1024
    assert settings.preview_cache_max_bytes == 100 * 1024 * 1024
    assert settings.parsed_cors_origins() == []
    assert not hasattr(settings, "firebase_credentials")


def test_settings_cors_allowlist_parsing_and_wildcard_guard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "TPW_CORS_ORIGINS",
        " https://tpw.pages.dev/ , http://localhost:5173, https://tpw.pages.dev ",
    )
    monkeypatch.setenv("TPW_PREVIEW_CACHE_MAX_BYTES", "52428800")

    settings = config.Settings(_env_file=None)
    assert settings.preview_cache_max_bytes == 52_428_800
    assert settings.parsed_cors_origins() == [
        "https://tpw.pages.dev",
        "http://localhost:5173",
    ]

    monkeypatch.setenv("TPW_CORS_ORIGINS", "https://tpw.pages.dev, *")
    wildcard_settings = config.Settings(_env_file=None)
    with pytest.raises(ValueError, match="Wildcard"):
        wildcard_settings.parsed_cors_origins()

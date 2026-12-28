"""Offline tests for Open-Meteo rain history, recent past_days fill, and gap reporting (T1.3)."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from tpw.config import HAMRIN_LAT, HAMRIN_LON
from tpw.db import RainDay, create_db_engine, make_session_factory, upgrade_database
from tpw.ingest.rain import (
    SOURCE_ARCHIVE,
    SOURCE_FORECAST,
    RainRecord,
    analyze_rain_gaps,
    fetch_rain_archive,
    fetch_rain_recent,
    format_gap_report,
    ingest_rain,
    parse_open_meteo_daily,
    upsert_rain_days,
)


def test_parse_open_meteo_daily_preserves_nulls_and_blocks_future_dates() -> None:
    payload = {
        "daily": {
            "time": ["2026-04-01", "2026-04-02", "2026-04-03"],
            "precipitation_sum": [12.4, None, 5.0],
        }
    }

    records = parse_open_meteo_daily(payload, source=SOURCE_ARCHIVE, max_date=date(2026, 4, 2))
    assert records == [
        RainRecord(date=date(2026, 4, 1), mm=12.4, source=SOURCE_ARCHIVE),
        RainRecord(date=date(2026, 4, 2), mm=None, source=SOURCE_ARCHIVE),
    ]


def test_parse_open_meteo_daily_rejects_mismatched_arrays() -> None:
    payload = {
        "daily": {
            "time": ["2026-04-01", "2026-04-02"],
            "precipitation_sum": [1.0],
        }
    }
    with pytest.raises(ValueError, match="length mismatch"):
        parse_open_meteo_daily(payload, source=SOURCE_ARCHIVE)


def test_fetch_rain_archive_and_recent_verify_params_and_retry() -> None:
    calls: list[httpx.URL] = []
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        if len(calls) == 1:
            return httpx.Response(502, json={"error": "upstream"})
        if "archive" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "daily": {
                        "time": ["2026-12-20", "2026-12-21", "2026-12-22"],
                        "precipitation_sum": [1.5, 0.0, None],
                    }
                },
            )
        return httpx.Response(
            200,
            json={
                "daily": {
                    "time": ["2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"],
                    "precipitation_sum": [0.2, 4.1, 0.0, 9.9],
                }
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        archive = fetch_rain_archive(
            start_date=date(2026, 12, 20),
            end_date=date(2026, 12, 22),
            client=client,
            max_retries=2,
            sleep_fn=sleeps.append,
        )
        recent = fetch_rain_recent(
            past_days=3,
            as_of_date=date(2026, 12, 23),
            client=client,
            max_retries=2,
            sleep_fn=sleeps.append,
        )

    assert len(sleeps) == 1
    assert len(calls) == 3
    arch_params = dict(calls[1].params)
    assert float(arch_params["latitude"]) == HAMRIN_LAT
    assert float(arch_params["longitude"]) == HAMRIN_LON
    assert arch_params["daily"] == "precipitation_sum"
    assert arch_params["timezone"] == "UTC"

    fc_params = dict(calls[2].params)
    assert fc_params["past_days"] == "3"
    assert fc_params["forecast_days"] == "1"
    assert fc_params["daily"] == "precipitation_sum"
    assert fc_params["timezone"] == "UTC"

    assert len(archive) == 3
    # 2026-12-24 must be excluded because as_of_date is 2026-12-23
    assert [r.date for r in recent] == [
        date(2026, 12, 21),
        date(2026, 12, 22),
        date(2026, 12, 23),
    ]


def test_upsert_precedence_archive_beats_forecast_and_fills_lag_gaps(tmp_path) -> None:
    db_url = f"sqlite:///{tmp_path / 'rain.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)

    try:
        with session_factory() as session:
            # First write provisional forecast for Dec 21-22
            ins1, upd1, skip1 = upsert_rain_days(
                session,
                [
                    RainRecord(date(2026, 12, 21), 5.0, SOURCE_FORECAST),
                    RainRecord(date(2026, 12, 22), 2.5, SOURCE_FORECAST),
                ],
            )
            session.commit()
            assert (ins1, upd1, skip1) == (2, 0, 0)

            # Archive arrives: Dec 21 upgrades forecast; null on Dec 22 preserves forecast
            ins2, upd2, skip2 = upsert_rain_days(
                session,
                [
                    RainRecord(date(2026, 12, 21), 4.2, SOURCE_ARCHIVE),
                    RainRecord(date(2026, 12, 22), None, SOURCE_ARCHIVE),
                ],
            )
            session.commit()
            assert (ins2, upd2, skip2) == (0, 1, 1)

            # Subsequent forecast must NOT downgrade authoritative archive row on Dec 21
            ins3, upd3, skip3 = upsert_rain_days(
                session,
                [
                    RainRecord(date(2026, 12, 21), 9.9, SOURCE_FORECAST),
                    RainRecord(date(2026, 12, 22), 2.5, SOURCE_FORECAST),
                ],
            )
            session.commit()
            assert (ins3, upd3, skip3) == (0, 0, 2)

            d21 = session.get(RainDay, date(2026, 12, 21))
            d22 = session.get(RainDay, date(2026, 12, 22))
            assert d21 is not None and d21.source == SOURCE_ARCHIVE and d21.mm == 4.2
            assert d22 is not None and d22.source == SOURCE_FORECAST and d22.mm == 2.5
    finally:
        engine.dispose()


def test_ingest_rain_reports_missing_dates_and_null_gaps(tmp_path) -> None:
    db_url = f"sqlite:///{tmp_path / 'gaps.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)

    try:
        with session_factory() as session:
            summary = ingest_rain(
                session,
                start_date=date(2026, 3, 1),
                end_date=date(2026, 3, 5),
                archive_records=[
                    RainRecord(date(2026, 3, 1), 10.0, SOURCE_ARCHIVE),
                    RainRecord(date(2026, 3, 2), None, SOURCE_ARCHIVE),
                    # 2026-03-03 omitted completely (missing gap)
                    RainRecord(date(2026, 3, 4), None, SOURCE_ARCHIVE),
                ],
                recent_records=[
                    RainRecord(date(2026, 3, 4), 6.5, SOURCE_FORECAST),
                    RainRecord(date(2026, 3, 5), 0.0, SOURCE_FORECAST),
                ],
            )

            assert summary.gaps.expected_days == 5
            assert summary.gaps.present_days == 4
            assert summary.gaps.missing_dates == (date(2026, 3, 3),)
            assert summary.gaps.null_value_dates == (date(2026, 3, 2),)
            assert summary.gaps.total_gap_days == 2
            assert summary.gaps.archive_days == 1
            assert summary.gaps.forecast_days == 2

            report = analyze_rain_gaps(session, date(2026, 3, 1), date(2026, 3, 5))
            assert report == summary.gaps
            text = format_gap_report(report)
            assert "2026-03-02" in text
            assert "2026-03-03" in text
            assert "total_gaps=2" in text
    finally:
        engine.dispose()

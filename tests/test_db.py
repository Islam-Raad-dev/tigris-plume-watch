"""Tests for PRD P8 database schema and Alembic migrations (T1.1)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from tpw.db.models import (
    Assessment,
    Feature,
    Label,
    ModelRun,
    RainDay,
    Scene,
)
from tpw.db.session import (
    create_db_engine,
    downgrade_database,
    make_session_factory,
    upgrade_database,
)

EXPECTED_TABLES = {
    "scene",
    "feature",
    "label",
    "rain_day",
    "model_run",
    "assessment",
}
DROPPED_TELEGRAM_TABLES = {"subscriber", "alert"}


def test_upgrade_from_empty_creates_all_prd_p8_tables(tmp_path: Path) -> None:
    db_path = tmp_path / "empty.db"
    db_url = f"sqlite:///{db_path}"

    upgrade_database(db_url)

    engine = create_db_engine(db_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert EXPECTED_TABLES.issubset(tables)
        assert DROPPED_TELEGRAM_TABLES.isdisjoint(tables)
        assert "alembic_version" in tables

        assert {"id", "acquired_at", "platform", "cloud", "valid", "reject_reason"}.issubset(
            {c["name"] for c in inspector.get_columns("scene")}
        )
        assert {"scene_id", "version", "values"}.issubset(
            {c["name"] for c in inspector.get_columns("feature")}
        )
        assert {"scene_id", "cls", "labeled_at", "pass", "source", "notes"}.issubset(
            {c["name"] for c in inspector.get_columns("label")}
        )
        assert {"date", "mm", "source"}.issubset(
            {c["name"] for c in inspector.get_columns("rain_day")}
        )
        assert {"id", "params", "train_range", "created_at"}.issubset(
            {c["name"] for c in inspector.get_columns("model_run")}
        )
        assert {"date", "state", "scene_id", "model_run_id", "reasons"}.issubset(
            {c["name"] for c in inspector.get_columns("assessment")}
        )
    finally:
        engine.dispose()


def test_upgrade_from_0002_drops_telegram_tables_and_preserves_data(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'existing_0002.db'}"
    upgrade_database(db_url, revision="0002_add_label_source")

    engine = create_db_engine(db_url)
    try:
        before_tables = set(inspect(engine).get_table_names())
        assert DROPPED_TELEGRAM_TABLES.issubset(before_tables)
        session_factory = make_session_factory(engine)
        with session_factory() as session:
            scene = Scene(
                id="S2C_38SMB_20260405_0_L2A",
                acquired_at=datetime(2026, 4, 5, 8, 0, tzinfo=UTC),
                platform="sentinel-2c",
                cloud=0.5,
                valid=True,
                reject_reason=None,
            )
            session.add(scene)
            session.flush()
            session.add(
                Assessment(
                    date=date(2026, 4, 5),
                    state="CHECK_NOW",
                    scene_id=scene.id,
                    model_run_id=None,
                    reasons=["CHECK_NOW_ANOMALOUS_AND_WIDE"],
                )
            )
            session.commit()
    finally:
        engine.dispose()

    upgrade_database(db_url, revision="head")

    engine = create_db_engine(db_url)
    try:
        after_tables = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.issubset(after_tables)
        assert DROPPED_TELEGRAM_TABLES.isdisjoint(after_tables)
        session_factory = make_session_factory(engine)
        with session_factory() as session:
            assert session.get(Scene, "S2C_38SMB_20260405_0_L2A") is not None
            saved_assessment = session.get(Assessment, date(2026, 4, 5))
            assert saved_assessment is not None
            assert saved_assessment.state == "CHECK_NOW"
    finally:
        engine.dispose()


def test_downgrade_to_base_and_reupgrade_succeeds(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'roundtrip.db'}"
    upgrade_database(db_url)
    downgrade_database(db_url, "base")

    engine = create_db_engine(db_url)
    try:
        tables_after_down = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.isdisjoint(tables_after_down)
    finally:
        engine.dispose()

    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    try:
        tables_after_up = set(inspect(engine).get_table_names())
        assert EXPECTED_TABLES.issubset(tables_after_up)
        assert DROPPED_TELEGRAM_TABLES.isdisjoint(tables_after_up)
    finally:
        engine.dispose()


def test_foreign_key_constraints_enforced_in_sqlite(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'fk.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)
    try:
        with session_factory() as session:
            session.add(
                Feature(
                    scene_id="NONEXISTENT_SCENE",
                    version="b0",
                    values={"dn_over_up": 0.95},
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
    finally:
        engine.dispose()


def test_utc_datetimes_and_full_model_roundtrip(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'models.db'}"
    upgrade_database(db_url)
    engine = create_db_engine(db_url)
    session_factory = make_session_factory(engine)

    baghdad_tz = timezone(timedelta(hours=3))
    acquired_local = datetime(2026, 4, 5, 10, 50, 0, tzinfo=baghdad_tz)

    try:
        with session_factory() as session:
            scene = Scene(
                id="S2A_38SMB_20260405_0_L2A",
                acquired_at=acquired_local,
                platform="sentinel-2a",
                cloud=1.2,
                valid=True,
                reject_reason=None,
            )
            run = ModelRun(
                id="b0-frozen",
                params={"thr_rz": 1.5},
                train_range="2024-05-30..2026-05-25",
                created_at=datetime(2026, 12, 26, 14, 0, tzinfo=UTC),
            )
            session.add_all([scene, run])
            session.flush()

            session.add_all(
                [
                    Feature(
                        scene_id=scene.id,
                        version="b0",
                        values={"dn_over_up": 0.615, "rz_dark": 3.52},
                    ),
                    Label(
                        scene_id=scene.id,
                        cls="wide",
                        labeled_at=datetime(2026, 12, 26, 14, 5, tzinfo=UTC),
                        pass_num=1,
                    ),
                    Label(
                        scene_id=scene.id,
                        cls="wide",
                        labeled_at=datetime(2026, 12, 26, 15, 5, tzinfo=UTC),
                        pass_num=2,
                    ),
                    RainDay(
                        date=date(2026, 3, 22),
                        mm=37.1,
                        source="open-meteo-archive",
                    ),
                    Assessment(
                        date=date(2026, 4, 5),
                        state="CHECK_NOW",
                        scene_id=scene.id,
                        model_run_id=run.id,
                        reasons=["wide_plume", "rz_dark_exceeded"],
                    ),
                ]
            )
            session.commit()

        with session_factory() as session:
            loaded_scene = session.get(Scene, "S2A_38SMB_20260405_0_L2A")
            assert loaded_scene is not None
            assert loaded_scene.acquired_at.tzinfo == UTC
            assert loaded_scene.acquired_at == datetime(2026, 4, 5, 7, 50, 0, tzinfo=UTC)

            labels = session.query(Label).filter_by(scene_id=loaded_scene.id).all()
            assert sorted(lbl.pass_num for lbl in labels) == [1, 2]

            loaded_assessment = session.get(Assessment, date(2026, 4, 5))
            assert loaded_assessment is not None
            assert loaded_assessment.state == "CHECK_NOW"
    finally:
        engine.dispose()

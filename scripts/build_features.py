"""Build and persist canonical PRD P6 F3 feature table (`f3_v1`) for all scenes (T2.5)."""

from __future__ import annotations

import logging

from tpw.config import configure_logging, get_settings
from tpw.db import create_db_engine, make_session_factory, upgrade_database
from tpw.process.features import FEATURE_VERSION_F3, build_and_persist_all_f3_features

logger = logging.getLogger(__name__)


def main() -> int:
    configure_logging()
    settings = get_settings()
    upgrade_database(settings.database_url)
    engine = create_db_engine(settings.database_url)
    session_factory = make_session_factory(engine)

    with session_factory() as session:
        vectors = build_and_persist_all_f3_features(session, feature_version=FEATURE_VERSION_F3)
        n_total = len(vectors)
        n_valid = sum(1 for v in vectors.values() if v.valid)
        n_b0_prep = sum(1 for v in vectors.values() if v.b0_prep_alert)
        logger.info(
            "Persisted %d F3 feature rows (%s): valid=%d, b0_prep_alerts=%d",
            n_total,
            FEATURE_VERSION_F3,
            n_valid,
            n_b0_prep,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

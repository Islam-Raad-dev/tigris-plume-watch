"""Export the deterministic OpenAPI 3.1 contract for `/api/v1` (T3.2, PRD P7)."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from tpw.api.app import create_app
from tpw.config import configure_logging

logger = logging.getLogger(__name__)
_SCRIPT_PARENT = Path(__file__).resolve().parents[1]
REPO_ROOT = _SCRIPT_PARENT.parent if _SCRIPT_PARENT.name == "backend" else _SCRIPT_PARENT
DEFAULT_OPENAPI_PATH = REPO_ROOT / "docs" / "openapi.json"


def export_openapi_schema(output_path: Path = DEFAULT_OPENAPI_PATH) -> Path:
    """Serialize `create_app().openapi()` deterministically to JSON."""
    app = create_app()
    spec = app.openapi()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(spec, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    logger.info("Exported OpenAPI schema (%d paths) to %s", len(spec.get("paths", {})), output_path)
    return output_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Export Tigris Plume Watch `/api/v1` OpenAPI JSON."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OPENAPI_PATH,
        help="Destination path for OpenAPI JSON (default: docs/openapi.json).",
    )
    return parser


def main() -> int:
    configure_logging()
    args = build_parser().parse_args()
    export_openapi_schema(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

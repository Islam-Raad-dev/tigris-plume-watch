"""Contract tests for T3.3 deployment artifacts (Dockerfile, .dockerignore, render.yaml)."""

from __future__ import annotations

from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]


def test_dockerfile_enforces_single_worker_memory_limits_and_non_root_user() -> None:
    dockerfile = (BACKEND_ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM python:3.12-slim" in dockerfile
    assert "libexpat1" in dockerfile
    assert "GDAL_CACHEMAX=32" in dockerfile
    assert "TPW_PREVIEW_CACHE_MAX_BYTES=104857600" in dockerfile
    assert "USER tpw" in dockerfile
    assert "--workers 1" in dockerfile
    assert "${PORT:-8000}" in dockerfile
    assert "COPY data" not in dockerfile
    assert "COPY .env" not in dockerfile


def test_dockerignore_excludes_local_data_secrets_and_private_research() -> None:
    lines = {
        line.strip()
        for line in (BACKEND_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    for required in (".git", ".venv", ".env", "data/", "feasibility/", "*.db", "*REPORT*.md"):
        assert required in lines, f"Missing {required!r} in .dockerignore"


def test_render_blueprint_uses_free_frankfurt_release_branch_and_no_secrets() -> None:
    render_yaml = (REPO_ROOT / "render.yaml").read_text(encoding="utf-8")
    assert "type: web" in render_yaml
    assert "runtime: docker" in render_yaml
    assert "plan: free" in render_yaml
    assert "region: frankfurt" in render_yaml
    assert "branch: release" in render_yaml
    assert "dockerfilePath: ./backend/Dockerfile" in render_yaml
    assert "dockerContext: ./backend" in render_yaml
    assert "healthCheckPath: /api/v1/health" in render_yaml
    assert "key: TPW_DATABASE_URL" in render_yaml
    assert "sync: false" in render_yaml
    assert 'value: "104857600"' in render_yaml
    assert 'value: "32"' in render_yaml
    assert "postgresql://" not in render_yaml
    assert "neon.tech" not in render_yaml

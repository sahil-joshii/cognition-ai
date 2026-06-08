"""Shared pytest fixtures.

Each test gets an isolated, file-backed SQLite database and a TestClient with
dependency overrides so no real Devin/GitHub calls are ever made (dry-run mode).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

from app.config import Settings
from app.database import get_session
from app.devin_client import DevinClient
from app.github_client import GitHubClient
from app.main import app, get_devin, get_github, get_settings


@pytest.fixture
def settings() -> Settings:
    return Settings(
        devin_api_key="",  # forces effective_dry_run
        devin_org_id="test-org",
        dry_run=True,
        github_token="",  # comments are skipped (best-effort)
        github_webhook_secret="",
        target_repo_full_name="sahil-joshii/superset",
        required_label="devin-ready",
    )


@pytest.fixture
def engine(tmp_path):
    db_file = tmp_path / "test.db"
    eng = create_engine(
        f"sqlite:///{db_file}", connect_args={"check_same_thread": False}
    )
    SQLModel.metadata.create_all(eng)
    return eng


@pytest.fixture
def client(settings, engine) -> Iterator[TestClient]:
    def _get_session() -> Iterator[Session]:
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_session] = _get_session
    app.dependency_overrides[get_devin] = lambda: DevinClient(settings)
    app.dependency_overrides[get_github] = lambda: GitHubClient(settings)
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()

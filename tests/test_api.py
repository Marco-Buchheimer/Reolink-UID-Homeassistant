"""API tests that do not require a physical camera."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1] / "reolink_uuid" / "app"
sys.path.insert(0, str(ROOT))

from reolink_uuid_addon.api import create_app  # noqa: E402
from reolink_uuid_addon.camera_manager import CameraManager  # noqa: E402
from reolink_uuid_addon.security import load_or_create_fernet, load_or_create_token  # noqa: E402
from reolink_uuid_addon.settings import Settings  # noqa: E402
from reolink_uuid_addon.storage import CameraStore  # noqa: E402


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    settings = Settings(
        data_dir=tmp_path,
        share_dir=tmp_path / "share",
        ingress_port=8099,
        log_level="info",
        poll_interval=10,
        discovery_interval=300,
        default_username="admin",
        supervisor_token=None,
        allow_local_dev=True,
    )
    settings.share_dir.mkdir()
    fernet = load_or_create_fernet(settings.key_file)
    token = load_or_create_token(settings.token_file)
    store = CameraStore(settings.cameras_file, fernet)
    manager = CameraManager(store, 10, 300)
    app = create_app(settings, manager, token)
    test_client = TestClient(app)
    test_client.token = token  # type: ignore[attr-defined]
    return test_client


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_uid_validate(client: TestClient) -> None:
    response = client.post("/api/uid/validate", json={"uid": "95270002FF7BA73Y"})
    assert response.status_code == 200
    assert response.json()["uid"] == "95270002FF7BA73Y"


def test_uid_validate_rejects_invalid(client: TestClient) -> None:
    response = client.post("/api/uid/validate", json={"uid": "nope"})
    assert response.status_code == 400


def test_integration_requires_token(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 401
    token = client.token  # type: ignore[attr-defined]
    ok = client.get("/api/v1/health", headers={"Authorization": f"Bearer {token}"})
    assert ok.status_code == 200


def test_empty_camera_list(client: TestClient) -> None:
    response = client.get("/api/cameras")
    assert response.status_code == 200
    assert response.json()["cameras"] == []

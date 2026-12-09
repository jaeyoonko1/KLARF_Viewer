from fastapi.testclient import TestClient

from app.main import create_app


def client(tmp_path):
    return TestClient(create_app(data_dir=tmp_path))


def test_health(tmp_path):
    response = client(tmp_path).get("/api/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_settings_survive_restart(tmp_path):
    client(tmp_path).put("/api/settings", json={"displayName": "테스트"})
    assert client(tmp_path).get("/api/settings").json() == {"displayName": "테스트"}


def test_settings_reject_non_object(tmp_path):
    response = client(tmp_path).put("/api/settings", json=[1, 2])
    assert response.status_code == 400
    assert "error" in response.json()


def test_javascript_mime_and_no_cache(tmp_path):
    response = client(tmp_path).get("/app.js")
    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]
    assert response.headers["cache-control"] == "no-cache"


def test_index_served(tmp_path):
    response = client(tmp_path).get("/")
    assert response.status_code == 200
    assert "<main" in response.text

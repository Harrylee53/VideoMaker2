import pytest
from fastapi.testclient import TestClient
from backend.app import create_app

@pytest.fixture
def client():
    app = create_app()
    return TestClient(app)

def test_backgrounds_endpoints(client):
    response = client.get("/api/v1/backgrounds")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_tts_endpoints(client):
    response = client.get("/api/v1/tts/voices")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_compilation_endpoints(client):
    response = client.get("/api/v1/compilations/config")
    assert response.status_code == 200
    assert "pause_seconds" in response.json()

def test_music_endpoints(client):
    response = client.get("/api/v1/music/available")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_subreddit_endpoints(client):
    response = client.get("/api/v1/subreddits/favorites")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_config_enhanced_endpoints(client):
    response = client.get("/api/v1/config/sections")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert "app" in response.json()

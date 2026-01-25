"""Integration tests for the testing API endpoints."""

import pytest
from fastapi.testclient import TestClient


class TestTestingAPI:
    """Test suite for testing API endpoints."""

    @pytest.fixture
    def client(self):
        """Create a test client for the API."""
        from backend.app import create_app

        app = create_app()
        return TestClient(app)

    def test_system_status_endpoint(self, client):
        """Test the system status endpoint."""
        response = client.get("/api/v1/testing/status")

        assert response.status_code == 200
        data = response.json()

        # Check response structure
        assert "timestamp" in data
        assert "checks" in data
        assert "overall_health" in data
        assert isinstance(data["overall_health"], int)
        assert 0 <= data["overall_health"] <= 100

        # Check that checks dictionary exists
        assert "backend" in data["checks"]
        assert "config_file" in data["checks"]

    def test_config_endpoint(self, client):
        """Test the configuration testing endpoint."""
        response = client.post("/api/v1/testing/config")

        assert response.status_code == 200
        data = response.json()

        assert "timestamp" in data
        assert "test_name" in data
        assert "checks" in data
        assert "overall_status" in data
        assert data["test_name"] == "Configuration Tests"
        assert data["overall_status"] in ["pass", "fail"]

    def test_tts_providers_endpoint(self, client):
        """Test the TTS providers testing endpoint."""
        response = client.post("/api/v1/testing/tts")

        assert response.status_code == 200
        data = response.json()

        assert "timestamp" in data
        assert "test_name" in data
        assert "providers" in data
        assert "overall_status" in data
        assert data["test_name"] == "TTS Provider Tests"

    def test_assets_endpoint(self, client):
        """Test the assets testing endpoint."""
        response = client.post("/api/v1/testing/assets")

        assert response.status_code == 200
        data = response.json()

        assert "timestamp" in data
        assert "test_name" in data
        assert "background_videos" in data
        assert "music" in data
        assert "overall_status" in data
        assert data["test_name"] == "Asset Tests"

    def test_upload_adapters_endpoint(self, client):
        """Test the upload adapters testing endpoint."""
        response = client.post("/api/v1/testing/upload-adapters")

        assert response.status_code == 200
        data = response.json()

        assert "timestamp" in data
        assert "test_name" in data
        assert "adapters" in data
        assert "overall_status" in data
        assert data["test_name"] == "Upload Adapter Tests"

    def test_video_generation_endpoint(self, client):
        """Test the video generation testing endpoint."""
        response = client.post("/api/v1/testing/video-generation")

        assert response.status_code == 200
        data = response.json()

        assert "timestamp" in data
        assert "test_name" in data
        assert "steps" in data
        assert "overall_status" in data
        assert data["test_name"] == "Video Generation Test"

    def test_api_endpoints_endpoint(self, client):
        """Test the API endpoints testing endpoint."""
        response = client.post("/api/v1/testing/api-endpoints")

        assert response.status_code == 200
        data = response.json()

        assert "timestamp" in data
        assert "test_name" in data
        assert "endpoints" in data
        assert "overall_status" in data
        assert data["test_name"] == "API Endpoint Tests"

    def test_run_all_endpoint(self, client):
        """Test the run all tests endpoint."""
        response = client.post("/api/v1/testing/run-all")

        assert response.status_code == 200
        data = response.json()

        assert "timestamp" in data
        assert "test_name" in data
        assert "tests" in data
        assert "overall_health" in data
        assert "summary" in data
        assert data["test_name"] == "Full Test Suite"

        # Verify all test categories are present
        assert "system_status" in data["tests"]
        assert "config" in data["tests"]
        assert "tts" in data["tests"]
        assert "assets" in data["tests"]
        assert "upload_adapters" in data["tests"]
        assert "video_generation" in data["tests"]
        assert "api_endpoints" in data["tests"]

    def test_all_endpoints_use_correct_methods(self, client):
        """Verify all endpoints use correct HTTP methods."""
        # GET endpoint
        response = client.get("/api/v1/testing/status")
        assert response.status_code == 200

        # POST endpoints should fail with GET
        post_endpoints = [
            "/api/v1/testing/config",
            "/api/v1/testing/tts",
            "/api/v1/testing/assets",
            "/api/v1/testing/upload-adapters",
            "/api/v1/testing/video-generation",
            "/api/v1/testing/api-endpoints",
            "/api/v1/testing/run-all",
        ]

        for endpoint in post_endpoints:
            # GET should fail or return wrong method
            get_response = client.get(endpoint)
            # Either 405 Method Not Allowed or 404
            assert get_response.status_code in [404, 405]

            # POST should succeed
            post_response = client.post(endpoint)
            assert post_response.status_code == 200

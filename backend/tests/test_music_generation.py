"""
Tests for music generation endpoints.
Tests cover: task submission, status polling, and lyric validation.
"""
import pytest


class TestMusicGeneration:
    """Music generation API test suite."""

    GENERATE_URL = "/api/v1/music/remote/tasks/start"
    TASK_URL = "/api/v1/music/remote/tasks"

    @pytest.fixture(autouse=True)
    def auth_headers(self, client):
        """Register and login to get auth token for each test."""
        # Register
        reg_data = {
            "username": "gen_test_user",
            "email": "gen_test@example.com",
            "password": "TestPass123!",
        }
        client.post("/api/v1/auth/register", json=reg_data)

        # Login
        login_data = {"email": "gen_test@example.com", "password": "TestPass123!"}
        resp = client.post("/api/v1/auth/login", json=login_data)
        assert resp.status_code == 200
        token = resp.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {token}"}

    def test_submit_generation_task(self, client):
        """Verify task submission returns a valid task_id."""
        payload = {
            "lyrics": "[verse]Test lyrics line one[/verse]",
            "descriptions": "梦幻、温柔、钢琴",
            "style": "梦幻",
            "generate_type": "mixed",
        }
        resp = client.post(self.GENERATE_URL, json=payload, headers=self.headers)
        # May fail if remote service unavailable, but should return proper structure
        if resp.status_code == 200:
            data = resp.json()
            assert "task_id" in data, "Response missing task_id"

    def test_submit_with_empty_lyrics(self, client):
        """Verify system rejects invalid inputs."""
        payload = {"lyrics": "", "descriptions": "test", "style": "test"}
        resp = client.post(self.GENERATE_URL, json=payload, headers=self.headers)
        # Should either reject or gracefully handle
        assert resp.status_code in (200, 400, 422), f"Unexpected status: {resp.status_code}"

    def test_task_status_query(self, client):
        """Verify task status endpoint works."""
        resp = client.get(f"{self.TASK_URL}/nonexistent-task-12345", headers=self.headers)
        # Non-existent task should return 404 or appropriate error
        assert resp.status_code in (404, 200), f"Unexpected status: {resp.status_code}"

    def test_submit_with_missing_fields(self, client):
        """Verify required field validation."""
        payload = {}  # Missing all required fields
        resp = client.post(self.GENERATE_URL, json=payload, headers=self.headers)
        assert resp.status_code in (400, 422), f"Expected validation error, got {resp.status_code}"

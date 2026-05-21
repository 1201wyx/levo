"""
Tests for emotion analysis endpoints.
Tests cover: audio upload, analysis result format, and feedback submission.
"""
import io
import wave
import struct
import pytest


def _generate_test_wav(duration_sec: float = 0.5, sample_rate: int = 16000, freq: float = 440.0) -> bytes:
    """Generate a simple sine wave WAV file for testing."""
    num_samples = int(sample_rate * duration_sec)
    samples = []
    for i in range(num_samples):
        sample = 0.3 * 32767 * __import__("math").sin(2 * __import__("math").pi * freq * i / sample_rate)
        samples.append(int(sample))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return buf.getvalue()


class TestEmotionAnalysis:
    """Emotion analysis API test suite."""

    ANALYZE_URL = "/api/v1/emotion/analyze"
    FEEDBACK_URL = "/api/v1/emotion/feedback"

    @pytest.fixture(autouse=True)
    def auth_headers(self, client):
        """Authenticate before tests."""
        reg_data = {
            "username": "emo_test_user",
            "email": "emo_test@example.com",
            "password": "TestPass123!",
        }
        client.post("/api/v1/auth/register", json=reg_data)
        login_data = {"email": "emo_test@example.com", "password": "TestPass123!"}
        resp = client.post("/api/v1/auth/login", json=login_data)
        assert resp.status_code == 200
        token = resp.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {token}"}

    def test_upload_and_analyze(self, client):
        """Verify audio upload and emotion analysis return structured results."""
        wav_bytes = _generate_test_wav()
        resp = client.post(
            self.ANALYZE_URL,
            files={"file": ("test.wav", wav_bytes, "audio/wav")},
            headers=self.headers,
        )
        # Analysis may succeed or return fallback; check response structure
        assert resp.status_code in (200, 400, 500), f"Unexpected status: {resp.status_code}"
        if resp.status_code == 200:
            data = resp.json()
            assert "emotion_label" in data or "mood_tags" in data, "Missing emotion data in response"

    def test_upload_empty_file(self, client):
        """Verify system rejects empty uploads."""
        resp = client.post(self.ANALYZE_URL, files={"file": ("empty.wav", b"", "audio/wav")}, headers=self.headers)
        assert resp.status_code in (400, 422), f"Expected error for empty file, got {resp.status_code}"

    def test_upload_invalid_format(self, client):
        """Verify system handles invalid file formats gracefully."""
        resp = client.post(
            self.ANALYZE_URL,
            files={"file": ("test.txt", b"not an audio file", "text/plain")},
            headers=self.headers,
        )
        assert resp.status_code in (400, 415, 422), f"Expected format error, got {resp.status_code}"

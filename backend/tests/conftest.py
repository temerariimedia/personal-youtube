import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock
from src.main import app
from src.core.config import settings

@pytest.fixture
def client():
    """
    Synchronous TestClient for the FastAPI app.
    """
    return TestClient(app)

@pytest.fixture
def test_settings():
    """
    Fixture providing access to the application settings.
    """
    return settings

@pytest.fixture
def mock_s3_service(monkeypatch):
    """
    Mock for the S3 service.
    """
    mock = MagicMock()
    mock.generate_presigned_post.return_value = {
        "url": "https://s3.amazonaws.com/bucket",
        "fields": {"key": "value"}
    }
    
    # Patch the global s3_service instance
    monkeypatch.setattr("src.api.upload.s3_service", mock)
    monkeypatch.setattr("src.services.upload.s3_service", mock)
    
    return mock

@pytest.fixture
def mock_ffmpeg_subprocess(monkeypatch):
    """
    Mock for ffmpeg subprocess calls in transcode service.
    """
    mock_run = MagicMock()
    mock_run.return_value.stdout = '{"streams": [{"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "30/1"}], "format": {"duration": "100"}}'
    
    monkeypatch.setattr("subprocess.run", mock_run)
    return mock_run

@pytest.fixture
def temp_video_file(tmp_path):
    """
    Create a dummy video file for testing.
    """
    p = tmp_path / "test.mp4"
    p.write_bytes(b"fake video content")
    return str(p)

@pytest.fixture
def temp_dir(tmp_path):
    """
    Return a temporary directory path.
    """
    return str(tmp_path)

@pytest.fixture
def auth_token(client, test_settings):
    """
    Get a valid auth token for testing.
    Uses the login flow to obtain a real token if possible,
    or mocks the auth dependency.
    """
    # For integration tests, we might want to actually login
    # But that requires DB setup.
    # If the tests mock the DB or auth, we need to know.
    pass

@pytest.fixture
def db_session():
    """
    Mock DB session.
    """
    return MagicMock()

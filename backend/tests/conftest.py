import json
import os
import sys
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

# Set test environment BEFORE any imports
os.environ["ENVIRONMENT"] = "test"

# Mock the entire database module before it's imported
_mock_engine = MagicMock()
_mock_engine.dispose = AsyncMock()

@asynccontextmanager
async def _mock_begin():
    mock_conn = MagicMock()
    mock_conn.run_sync = MagicMock()
    yield mock_conn

_mock_engine.begin = _mock_begin

# Create a mock database module
_mock_db_module = MagicMock()
_mock_db_module.engine = _mock_engine
_mock_db_module.AsyncSessionLocal = MagicMock()
_mock_db_module.get_db = MagicMock()

# Insert the mock into sys.modules before any real imports
sys.modules["src.core.database"] = _mock_db_module

import pytest
from fastapi.testclient import TestClient

# Now import app (it will use our mocked database module)
from src.main import app
from src.core.config import settings
from src.core.security import create_access_token

# Reference to the mocked get_db for dependency override
get_db = _mock_db_module.get_db

@pytest.fixture
def mock_db():
    """Mock AsyncSession for database operations."""
    mock_session = AsyncMock()

    # Mock common session methods
    mock_session.add = MagicMock()
    mock_session.delete = MagicMock()
    mock_session.commit = AsyncMock()
    mock_session.rollback = AsyncMock()
    mock_session.refresh = AsyncMock()
    mock_session.get = AsyncMock(return_value=None)
    mock_session.execute = AsyncMock()
    mock_session.scalar = AsyncMock(return_value=None)
    mock_session.scalars = AsyncMock()

    return mock_session


@pytest.fixture
def client(mock_db):
    """TestClient with database dependency overridden."""
    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()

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
    mock.landing_bucket = "test-bucket"
    mock.output_bucket = "test-output-bucket"
    mock.create_multipart_upload.return_value = "test-upload-id"
    mock.client = MagicMock()
    mock.client.upload_part.return_value = {"ETag": "test-etag"}

    # Patch the s3_service in the services module where it's actually used
    monkeypatch.setattr("src.services.upload.s3_service", mock)

    return mock

@pytest.fixture
def mock_ffmpeg_subprocess(monkeypatch):
    """
    Mock for ffmpeg/ffprobe subprocess calls in transcode service.
    Properly distinguishes between ffprobe and ffmpeg commands.
    """
    def mock_run(cmd, *args, **kwargs):
        result = MagicMock()
        result.returncode = 0
        result.stderr = ""

        # Check if this is an ffprobe call
        if cmd and ("ffprobe" in str(cmd[0]) or (isinstance(cmd, list) and any("ffprobe" in str(c) for c in cmd))):
            result.stdout = json.dumps({
                "streams": [{"codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080, "r_frame_rate": "30/1"}],
                "format": {"duration": "100.0"}
            })
        else:
            # FFmpeg transcoding/thumbnail call
            result.stdout = ""

        return result

    mock = MagicMock(side_effect=mock_run)
    monkeypatch.setattr("subprocess.run", mock)
    return mock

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
def auth_token(test_settings):
    """
    Generate a valid access token for testing.
    """
    return create_access_token(data={"sub": test_settings.admin_username})

@pytest.fixture
def db_session(mock_db):
    """
    Mock DB session - alias for mock_db for backward compatibility.
    """
    return mock_db

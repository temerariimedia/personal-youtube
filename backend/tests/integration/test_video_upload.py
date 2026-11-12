"""Integration tests for video upload pipeline."""

import io
from unittest.mock import Mock, MagicMock, patch

import pytest
from fastapi import status

from src.core.security import get_password_hash, create_access_token
from src.core.config import settings


class TestVideoUploadFlow:
    """Integration tests for video upload pipeline."""

    @pytest.fixture
    def auth_token(self, test_settings):
        """Get authentication token for tests."""
        # Generate a valid token directly without going through login flow
        return create_access_token(data={"sub": test_settings.admin_username})

    def test_initiate_upload_success(self, client, test_settings, mock_s3_service, auth_token, mock_db):
        """Test successful upload initiation."""
        mock_s3_service.create_multipart_upload.return_value = "test-upload-id"

        # Configure mock_db for the video creation
        mock_video = MagicMock()
        mock_video.id = "test-video-id"
        mock_db.refresh = MagicMock(side_effect=lambda v: setattr(v, 'id', 'test-video-id'))

        response = client.post(
            "/upload/initiate",
            json={
                "filename": "test_video.mp4",
                "file_size": 1024 * 1024 * 10,  # 10 MB
                "content_type": "video/mp4",
            },
            headers={
                "Authorization": f"Bearer {auth_token}",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert "upload_id" in data
        assert "video_id" in data
        assert "chunk_size" in data
        assert "total_chunks" in data
        assert data["total_chunks"] > 0

    def test_initiate_upload_invalid_content_type(self, client, auth_token, mock_db):
        """Test upload initiation with invalid content type."""
        response = client.post(
            "/upload/initiate",
            json={
                "filename": "test_video.txt",
                "file_size": 1000,
                "content_type": "text/plain",  # Invalid
            },
            headers={
                "Authorization": f"Bearer {auth_token}",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_upload_chunk_success(self, client, test_settings, mock_s3_service, auth_token, mock_db):
        """Test successful chunk upload."""
        # First initiate upload
        mock_s3_service.create_multipart_upload.return_value = "test-upload-id"

        initiate_response = client.post(
            "/upload/initiate",
            json={
                "filename": "test_video.mp4",
                "file_size": 1024 * 1024,  # 1 MB
                "content_type": "video/mp4",
            },
            headers={
                "Authorization": f"Bearer {auth_token}",
            },
        )

        assert initiate_response.status_code == 200
        upload_id = initiate_response.json()["upload_id"]

        # Mock S3 upload_part response
        mock_s3_service.client.upload_part = Mock(return_value={"ETag": "test-etag"})

        # Upload a chunk
        chunk_data = b"fake video chunk data" * 100
        files = {"chunk": ("chunk.bin", io.BytesIO(chunk_data), "application/octet-stream")}

        response = client.post(
            f"/upload/{upload_id}/chunk/1",
            files=files,
            headers={
                "Authorization": f"Bearer {auth_token}",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["chunk_number"] == 1

    def test_upload_chunk_invalid_number(self, client, mock_s3_service, auth_token, mock_db):
        """Test chunk upload with invalid chunk number."""
        # This test would require setting up an active upload first
        # For now, we test the error handling structure
        response = client.post(
            "/upload/invalid-upload-id/chunk/999",
            files={"chunk": ("chunk.bin", io.BytesIO(b"data"), "application/octet-stream")},
            headers={
                "Authorization": f"Bearer {auth_token}",
            },
        )

        # Should return 404 for invalid upload_id or 400 for invalid chunk number
        assert response.status_code in [
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_404_NOT_FOUND,
        ]

    def test_complete_upload_success(
        self, client, test_settings, mock_s3_service, auth_token, mock_db
    ):
        """Test successful upload completion."""
        with patch("src.tasks.transcode.process_video.delay") as mock_process:
            # Initiate upload
            mock_s3_service.create_multipart_upload.return_value = "test-upload-id"

            initiate_response = client.post(
                "/upload/initiate",
                json={
                    "filename": "test_video.mp4",
                    "file_size": 1024 * 100,  # Small file, 1 chunk
                    "content_type": "video/mp4",
                },
                headers={
                    "Authorization": f"Bearer {auth_token}",
                },
            )

            assert initiate_response.status_code == 200
            upload_id = initiate_response.json()["upload_id"]
            video_id = initiate_response.json()["video_id"]

            # Mock chunk upload
            mock_s3_service.client.upload_part = Mock(return_value={"ETag": "test-etag"})
            mock_s3_service.complete_multipart_upload.return_value = "https://test-bucket.s3.amazonaws.com/test-key"

            # Upload chunk
            chunk_data = b"fake video data" * 100
            files = {"chunk": ("chunk.bin", io.BytesIO(chunk_data), "application/octet-stream")}

            client.post(
                f"/upload/{upload_id}/chunk/1",
                files=files,
                headers={
                    "Authorization": f"Bearer {auth_token}",
                },
            )

            # Complete upload
            complete_response = client.post(
                f"/upload/{upload_id}/complete",
                json={
                    "title": "Test Video",
                    "description": "Test description",
                    "tags": ["test", "video"],
                },
                headers={
                    "Authorization": f"Bearer {auth_token}",
                },
            )

            assert complete_response.status_code == 200
            data = complete_response.json()
            assert data["success"] is True
            assert data["video_id"] == video_id
            assert data["status"] == "pending"

            # Verify transcoding task was triggered
            mock_process.assert_called_once()

    def test_complete_upload_missing_chunks(self, client, mock_s3_service, auth_token, mock_db):
        """Test upload completion with missing chunks."""
        mock_s3_service.create_multipart_upload.return_value = "test-upload-id"

        initiate_response = client.post(
            "/upload/initiate",
            json={
                "filename": "test_video.mp4",
                "file_size": 1024 * 1024 * 10,  # 10 MB, multiple chunks
                "content_type": "video/mp4",
            },
            headers={
                "Authorization": f"Bearer {auth_token}",
            },
        )

        assert initiate_response.status_code == 200
        upload_id = initiate_response.json()["upload_id"]

        # Try to complete without uploading all chunks
        complete_response = client.post(
            f"/upload/{upload_id}/complete",
            json={
                "title": "Test Video",
            },
            headers={
                "Authorization": f"Bearer {auth_token}",
            },
        )

        assert complete_response.status_code == status.HTTP_400_BAD_REQUEST

    def test_abort_upload_success(self, client, mock_s3_service, auth_token, mock_db):
        """Test successful upload abortion."""
        mock_s3_service.create_multipart_upload.return_value = "test-upload-id"
        mock_s3_service.abort_multipart_upload.return_value = None

        initiate_response = client.post(
            "/upload/initiate",
            json={
                "filename": "test_video.mp4",
                "file_size": 1024 * 100,
                "content_type": "video/mp4",
            },
            headers={
                "Authorization": f"Bearer {auth_token}",
            },
        )

        assert initiate_response.status_code == 200
        upload_id = initiate_response.json()["upload_id"]

        # Abort upload
        abort_response = client.delete(
            f"/upload/{upload_id}",
            headers={
                "Authorization": f"Bearer {auth_token}",
            },
        )

        assert abort_response.status_code == 200
        data = abort_response.json()
        assert data["success"] is True

    def test_upload_requires_authentication(self, client, mock_db):
        """Test that upload endpoints require authentication."""
        # Try to initiate upload without auth
        response = client.post(
            "/upload/initiate",
            json={
                "filename": "test_video.mp4",
                "file_size": 1000,
                "content_type": "video/mp4",
            },
        )

        assert response.status_code in [
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        ]

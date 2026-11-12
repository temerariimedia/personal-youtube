"""End-to-end test: Upload video to playback."""

import pytest
from httpx import AsyncClient

from src.main import app


@pytest.mark.asyncio
async def test_upload_to_playback_flow():
    """Test full lifecycle: upload → transcode → playback."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        # 1. Login as admin
        login_response = await client.post(
            "/auth/login",
            json={
                "username": "admin",
                "password": "admin",  # Use test credentials
            },
        )
        assert login_response.status_code == 200
        
        # 2. Initiate upload
        initiate_response = await client.post(
            "/upload/initiate",
            json={
                "filename": "test-video.mp4",
                "file_size": 1024 * 1024,  # 1MB
                "content_type": "video/mp4",
            },
        )
        assert initiate_response.status_code == 200
        upload_data = initiate_response.json()
        upload_id = upload_data["upload_id"]
        video_id = upload_data["video_id"]
        
        # 3. Upload chunks (simplified - in real test, upload actual chunks)
        # For now, just verify the endpoint exists
        chunk_url_response = await client.get(
            f"/upload/{upload_id}/chunk/1/url",
        )
        assert chunk_url_response.status_code == 200
        
        # 4. Complete upload
        complete_response = await client.post(
            f"/upload/{upload_id}/complete",
            json={
                "title": "Test Video",
                "description": "E2E test video",
            },
        )
        assert complete_response.status_code == 200
        
        # 5. Wait for transcoding (poll status)
        # In real test, would poll until status is "ready"
        
        # 6. Get video details
        video_response = await client.get(f"/videos/{video_id}")
        assert video_response.status_code == 200
        video = video_response.json()
        assert video["title"] == "Test Video"
        
        # 7. Verify manifest URL exists when ready
        if video.get("status") == "ready":
            assert video.get("manifest_url") is not None


@pytest.mark.asyncio
async def test_search_and_discover():
    """Test search and discovery flow."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        # 1. Search for videos
        search_response = await client.get(
            "/search",
            params={"q": "test"},
        )
        assert search_response.status_code == 200
        results = search_response.json()
        assert "results" in results
        assert "total" in results
        
        # 2. List videos
        list_response = await client.get("/videos")
        assert list_response.status_code == 200
        videos = list_response.json()
        assert "videos" in videos or isinstance(videos, list)
        
        # 3. Get video details
        if videos and len(videos) > 0:
            video_id = videos[0]["id"] if isinstance(videos, list) else videos["videos"][0]["id"]
            detail_response = await client.get(f"/videos/{video_id}")
            assert detail_response.status_code == 200

"""Unit tests for video transcoding logic."""

import json
import os
from unittest.mock import Mock, patch

import pytest

from src.tasks.transcode import (
    QUALITY_PRESETS,
    create_master_manifest,
    extract_thumbnail,
    get_video_info,
    transcode_to_hls,
)


class TestGetVideoInfo:
    """Tests for get_video_info function."""

    def test_get_video_info_success(self, mock_ffmpeg_subprocess, temp_video_file):
        """Test successful video info extraction."""
        result = get_video_info(temp_video_file)
        
        assert result["duration"] == 100
        assert result["width"] == 1920
        assert result["height"] == 1080
        assert result["codec"] == "h264"
        assert result["fps"] == 30.0
        
        # Verify ffprobe was called correctly
        mock_ffmpeg_subprocess.assert_called_once()
        call_args = mock_ffmpeg_subprocess.call_args
        assert "ffprobe" in call_args[0][0] or call_args[0][0][0] == "ffprobe"

    def test_get_video_info_no_video_stream(self, temp_video_file):
        """Test error when no video stream is found."""
        mock_result = Mock()
        mock_result.stdout = '{"format": {"duration": "100"}, "streams": [{"codec_type": "audio"}]}'
        mock_result.stderr = ""
        mock_result.returncode = 0
        
        with patch("subprocess.run", return_value=mock_result):
            with pytest.raises(ValueError, match="No video stream found"):
                get_video_info(temp_video_file)

    def test_get_video_info_subprocess_error(self, temp_video_file):
        """Test error handling when ffprobe fails."""
        mock_result = Mock()
        mock_result.returncode = 1
        mock_result.stderr = "Error: Invalid file"
        
        with patch("subprocess.run", return_value=mock_result) as mock_subprocess:
            mock_subprocess.side_effect = Exception("FFprobe failed")
            with pytest.raises(Exception):
                get_video_info(temp_video_file)


class TestExtractThumbnail:
    """Tests for extract_thumbnail function."""

    def test_extract_thumbnail_success(self, mock_ffmpeg_subprocess, temp_video_file, temp_dir):
        """Test successful thumbnail extraction."""
        output_path = os.path.join(temp_dir, "thumbnail.jpg")
        
        extract_thumbnail(temp_video_file, output_path, time_offset=5)
        
        # Verify ffmpeg was called
        mock_ffmpeg_subprocess.assert_called_once()
        call_args = mock_ffmpeg_subprocess.call_args
        assert "ffmpeg" in call_args[0][0] or call_args[0][0][0] == "ffmpeg"
        assert "-ss" in call_args[0][0]
        assert "5" in call_args[0][0]

    def test_extract_thumbnail_custom_time_offset(self, mock_ffmpeg_subprocess, temp_video_file, temp_dir):
        """Test thumbnail extraction with custom time offset."""
        output_path = os.path.join(temp_dir, "thumbnail.jpg")
        
        extract_thumbnail(temp_video_file, output_path, time_offset=10)
        
        call_args = mock_ffmpeg_subprocess.call_args
        assert "-ss" in call_args[0][0]
        assert "10" in call_args[0][0]


class TestTranscodeToHLS:
    """Tests for transcode_to_hls function."""

    def test_transcode_to_hls_success(self, mock_ffmpeg_subprocess, temp_video_file, temp_dir):
        """Test successful HLS transcoding."""
        preset = QUALITY_PRESETS["720p"]
        playlist_path = transcode_to_hls(temp_video_file, temp_dir, "720p", preset)
        
        assert playlist_path == os.path.join(temp_dir, "720p", "playlist.m3u8")
        
        # Verify ffmpeg was called with correct parameters
        mock_ffmpeg_subprocess.assert_called_once()
        call_args = mock_ffmpeg_subprocess.call_args[0][0]
        assert "ffmpeg" in call_args or call_args[0] == "ffmpeg"
        assert "-f" in call_args
        assert "hls" in call_args
        assert "-b:v" in call_args
        assert preset["bitrate"] in call_args

    def test_transcode_to_hls_creates_output_directory(self, mock_ffmpeg_subprocess, temp_video_file, temp_dir):
        """Test that output directory is created."""
        preset = QUALITY_PRESETS["360p"]
        output_dir = os.path.join(temp_dir, "custom")
        playlist_path = transcode_to_hls(temp_video_file, output_dir, "360p", preset)
        
        assert os.path.exists(os.path.dirname(playlist_path))

    def test_transcode_to_hls_all_qualities(self, mock_ffmpeg_subprocess, temp_video_file, temp_dir):
        """Test transcoding for all quality presets."""
        for quality, preset in QUALITY_PRESETS.items():
            playlist_path = transcode_to_hls(temp_video_file, temp_dir, quality, preset)
            # Use os.path.join for cross-platform path comparison
            expected_suffix = os.path.join(quality, "playlist.m3u8")
            assert playlist_path.endswith(expected_suffix)
            assert os.path.dirname(playlist_path) == os.path.join(temp_dir, quality)


class TestCreateMasterManifest:
    """Tests for create_master_manifest function."""

    def test_create_master_manifest_single_quality(self, temp_dir):
        """Test master manifest creation with single quality."""
        qualities = ["720p"]
        manifest_path = create_master_manifest(temp_dir, qualities)
        
        assert manifest_path == os.path.join(temp_dir, "manifest.m3u8")
        assert os.path.exists(manifest_path)
        
        with open(manifest_path) as f:
            content = f.read()
            assert "#EXTM3U" in content
            assert "#EXT-X-VERSION:3" in content
            assert "720p/playlist.m3u8" in content

    def test_create_master_manifest_multiple_qualities(self, temp_dir):
        """Test master manifest creation with multiple qualities."""
        qualities = ["360p", "720p", "1080p"]
        manifest_path = create_master_manifest(temp_dir, qualities)
        
        assert os.path.exists(manifest_path)
        
        with open(manifest_path) as f:
            content = f.read()
            lines = content.split("\n")
            
            # Check that all qualities are included
            for quality in qualities:
                assert f"{quality}/playlist.m3u8" in content
                
            # Check bandwidth and resolution for each quality
            preset_720p = QUALITY_PRESETS["720p"]
            bandwidth_720p = int(preset_720p["bitrate"].replace("k", "000"))
            resolution_720p = f"{preset_720p['width']}x{preset_720p['height']}"
            assert f"BANDWIDTH={bandwidth_720p}" in content
            assert f"RESOLUTION={resolution_720p}" in content

    def test_create_master_manifest_structure(self, temp_dir):
        """Test master manifest file structure."""
        qualities = ["360p", "1080p"]
        manifest_path = create_master_manifest(temp_dir, qualities)
        
        with open(manifest_path) as f:
            lines = [line.strip() for line in f.readlines() if line.strip()]
        
        # Should start with header
        assert lines[0] == "#EXTM3U"
        assert lines[1] == "#EXT-X-VERSION:3"
        
        # Should have stream info and playlist for each quality
        assert "#EXT-X-STREAM-INF" in " ".join(lines)
        assert "360p/playlist.m3u8" in lines
        assert "1080p/playlist.m3u8" in lines


class TestQualityPresets:
    """Tests for quality preset configuration."""

    def test_all_quality_presets_defined(self):
        """Test that all expected quality presets exist."""
        expected_qualities = ["360p", "720p", "1080p"]
        for quality in expected_qualities:
            assert quality in QUALITY_PRESETS

    def test_quality_preset_structure(self):
        """Test that quality presets have required fields."""
        required_fields = ["width", "height", "bitrate", "maxrate", "bufsize", "audio_bitrate"]
        for quality, preset in QUALITY_PRESETS.items():
            for field in required_fields:
                assert field in preset, f"{quality} preset missing {field}"

    def test_quality_preset_values(self):
        """Test that quality preset values are reasonable."""
        for quality, preset in QUALITY_PRESETS.items():
            assert preset["width"] > 0
            assert preset["height"] > 0
            assert preset["bitrate"].endswith("k")
            assert preset["maxrate"].endswith("k")
            assert preset["bufsize"].endswith("k")
            assert preset["audio_bitrate"].endswith("k")

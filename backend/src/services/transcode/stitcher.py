"""Chunk stitching service for merging transcoded chunks into final HLS segments."""

import os
import subprocess
import tempfile
from typing import Any

from src.core.config import settings
from src.services.s3 import s3_service


class ChunkStitcher:
    """Merges transcoded chunks into final HLS playlists."""

    def __init__(self):
        """Initialize stitcher."""
        self.ffmpeg_path = settings.ffmpeg_path

    def stitch_chunks(
        self,
        video_id: str,
        quality: str,
        chunk_results: list[dict[str, Any]],
        output_dir: str,
    ) -> dict[str, Any]:
        """Stitch transcoded chunks into final HLS segments.

        Args:
            video_id: Video ID
            quality: Quality level (360p, 720p, etc.)
            chunk_results: List of completed chunk transcoding results
            output_dir: Directory for output files

        Returns:
            Stitching results with playlist path
        """
        os.makedirs(output_dir, exist_ok=True)

        # Sort chunks by index
        sorted_chunks = sorted(chunk_results, key=lambda x: x.get("chunk_index", 0))

        # Download all chunks
        chunk_files = []
        for chunk in sorted_chunks:
            chunk_s3_key = chunk.get("result_s3_key") or chunk.get("s3_key")
            if not chunk_s3_key:
                continue

            local_chunk_path = os.path.join(output_dir, f"chunk_{chunk['chunk_index']}.ts")
            s3_service.download_file(chunk_s3_key, local_chunk_path)
            chunk_files.append(local_chunk_path)

        if not chunk_files:
            raise ValueError("No chunk files to stitch")

        # Create concat file list for FFmpeg
        concat_file = os.path.join(output_dir, "concat_list.txt")
        with open(concat_file, "w") as f:
            for chunk_file in chunk_files:
                f.write(f"file '{os.path.abspath(chunk_file)}'\n")

        # Stitch chunks using FFmpeg concat demuxer
        output_playlist = os.path.join(output_dir, "playlist.m3u8")
        output_segment_pattern = os.path.join(output_dir, "segment_%03d.ts")

        cmd = [
            self.ffmpeg_path,
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_file,
            "-c", "copy",  # Copy streams without re-encoding
            "-f", "hls",
            "-hls_time", "6",
            "-hls_playlist_type", "vod",
            "-hls_segment_filename", output_segment_pattern,
            output_playlist,
        ]

        subprocess.run(cmd, check=True, capture_output=True)

        # Validate continuity
        self._validate_playlist(output_playlist)

        return {
            "playlist_path": output_playlist,
            "quality": quality,
            "chunks_stitched": len(chunk_files),
            "output_dir": output_dir,
        }

    def _validate_playlist(self, playlist_path: str) -> None:
        """Validate HLS playlist for continuity.

        Args:
            playlist_path: Path to playlist file

        Raises:
            ValueError: If playlist is invalid
        """
        if not os.path.exists(playlist_path):
            raise ValueError(f"Playlist file not found: {playlist_path}")

        with open(playlist_path, "r") as f:
            content = f.read()

        # Basic validation: check for required HLS tags
        required_tags = ["#EXTM3U", "#EXT-X-VERSION"]
        for tag in required_tags:
            if tag not in content:
                raise ValueError(f"Invalid playlist: missing {tag}")

    def create_master_manifest(
        self,
        output_dir: str,
        qualities: list[str],
        video_id: str,
    ) -> str:
        """Create master HLS manifest with all quality variants.

        Args:
            output_dir: Output directory
            qualities: List of quality levels
            video_id: Video ID

        Returns:
            Path to master manifest
        """
        manifest_path = os.path.join(output_dir, "manifest.m3u8")

        lines = ["#EXTM3U", "#EXT-X-VERSION:3"]

        # Quality presets for bandwidth calculation
        quality_bandwidths = {
            "360p": 800000,
            "720p": 2500000,
            "1080p": 5000000,
            "1440p": 8000000,
            "2160p": 20000000,
        }

        quality_resolutions = {
            "360p": "640x360",
            "720p": "1280x720",
            "1080p": "1920x1080",
            "1440p": "2560x1440",
            "2160p": "3840x2160",
        }

        for quality in qualities:
            bandwidth = quality_bandwidths.get(quality, 1000000)
            resolution = quality_resolutions.get(quality, "640x360")

            lines.append(
                f"#EXT-X-STREAM-INF:BANDWIDTH={bandwidth},RESOLUTION={resolution}"
            )
            lines.append(f"{quality}/playlist.m3u8")

        with open(manifest_path, "w") as f:
            f.write("\n".join(lines))

        return manifest_path

    def upload_stitched_output(
        self,
        video_id: str,
        quality: str,
        stitched_result: dict[str, Any],
    ) -> dict[str, Any]:
        """Upload stitched HLS files to S3.

        Args:
            video_id: Video ID
            quality: Quality level
            stitched_result: Result from stitch_chunks

        Returns:
            Upload results with S3 keys
        """
        output_dir = stitched_result["output_dir"]
        output_prefix = f"videos/{video_id}/{quality}"

        uploaded_files = []

        # Upload all files in output directory
        for root, dirs, files in os.walk(output_dir):
            for file in files:
                local_path = os.path.join(root, file)
                relative_path = os.path.relpath(local_path, output_dir)
                s3_key = f"{output_prefix}/{relative_path}".replace("\\", "/")

                # Determine content type
                if file.endswith(".m3u8"):
                    content_type = "application/vnd.apple.mpegurl"
                elif file.endswith(".ts"):
                    content_type = "video/MP2T"
                else:
                    content_type = "application/octet-stream"

                s3_service.upload_file(
                    local_path,
                    s3_key,
                    bucket=s3_service.output_bucket,
                    content_type=content_type,
                )

                uploaded_files.append({
                    "filename": file,
                    "s3_key": s3_key,
                    "content_type": content_type,
                })

        return {
            "quality": quality,
            "uploaded_files": uploaded_files,
            "playlist_s3_key": f"{output_prefix}/playlist.m3u8",
        }

    def process_all_qualities(
        self,
        video_id: str,
        quality_results: dict[str, list[dict[str, Any]]],
        work_dir: str,
    ) -> dict[str, Any]:
        """Stitch chunks for all quality levels.

        Args:
            video_id: Video ID
            quality_results: Dict mapping quality to chunk results
            work_dir: Working directory

        Returns:
            Complete stitching results
        """
        stitched_results = {}

        for quality, chunk_results in quality_results.items():
            quality_output_dir = os.path.join(work_dir, "stitched", quality)
            os.makedirs(quality_output_dir, exist_ok=True)

            # Stitch chunks for this quality
            stitched = self.stitch_chunks(
                video_id,
                quality,
                chunk_results,
                quality_output_dir,
            )

            # Upload stitched output
            uploaded = self.upload_stitched_output(video_id, quality, stitched)

            stitched_results[quality] = {
                **stitched,
                **uploaded,
            }

        # Create master manifest
        master_manifest = self.create_master_manifest(
            os.path.join(work_dir, "stitched"),
            list(quality_results.keys()),
            video_id,
        )

        # Upload master manifest
        master_manifest_s3_key = f"videos/{video_id}/manifest.m3u8"
        s3_service.upload_file(
            master_manifest,
            master_manifest_s3_key,
            bucket=s3_service.output_bucket,
            content_type="application/vnd.apple.mpegurl",
        )

        return {
            "video_id": video_id,
            "qualities": stitched_results,
            "master_manifest_s3_key": master_manifest_s3_key,
        }


# Singleton instance
stitcher = ChunkStitcher()

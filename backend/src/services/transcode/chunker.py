"""Video chunking service for distributed transcoding.

Splits raw video into GOP-aligned chunks for parallel processing.
"""

import json
import os
import subprocess
import tempfile
from typing import Any

from src.core.config import settings
from src.services.s3 import s3_service


class VideoChunker:
    """Splits video into chunks for distributed transcoding."""

    def __init__(self, chunk_duration: int = 5):
        """Initialize chunker.

        Args:
            chunk_duration: Duration of each chunk in seconds (default: 5)
        """
        self.chunk_duration = chunk_duration
        self.ffmpeg_path = settings.ffmpeg_path
        self.ffprobe_path = settings.ffprobe_path

    def get_video_info(self, file_path: str) -> dict[str, Any]:
        """Get video metadata using ffprobe."""
        cmd = [
            self.ffprobe_path,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            file_path,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)

        # Find video stream
        video_stream = None
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video":
                video_stream = stream
                break

        if not video_stream:
            raise ValueError("No video stream found")

        duration = float(data.get("format", {}).get("duration", 0))
        width = int(video_stream.get("width", 0))
        height = int(video_stream.get("height", 0))

        return {
            "duration": int(duration),
            "width": width,
            "height": height,
            "codec": video_stream.get("codec_name"),
            "fps": eval(video_stream.get("r_frame_rate", "30/1")),
            "gop_size": int(video_stream.get("gop_size", 30)),
        }

    def find_keyframes(self, file_path: str) -> list[float]:
        """Find keyframe timestamps (I-frames) for GOP alignment."""
        cmd = [
            self.ffprobe_path,
            "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "packet=pts_time,flags",
            "-of", "csv=p=0",
            file_path,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        keyframes = []

        for line in result.stdout.strip().split("\n"):
            if not line:
                continue
            parts = line.split(",")
            if len(parts) >= 2:
                pts_time = float(parts[0])
                flags = parts[1] if len(parts) > 1 else ""
                # Check if this is a keyframe (I-frame)
                if "K" in flags or pts_time == 0.0:
                    keyframes.append(pts_time)

        return sorted(keyframes)

    def split_video(
        self,
        input_path: str,
        output_dir: str,
        video_id: str,
    ) -> list[dict[str, Any]]:
        """Split video into GOP-aligned chunks.

        Args:
            input_path: Path to input video file
            output_dir: Directory to store chunks
            video_id: Video ID for naming

        Returns:
            List of chunk metadata dictionaries
        """
        os.makedirs(output_dir, exist_ok=True)

        # Get video info
        video_info = self.get_video_info(input_path)
        duration = video_info["duration"]
        gop_size = video_info.get("gop_size", 30)
        fps = video_info["fps"]

        # Find keyframes for GOP alignment
        keyframes = self.find_keyframes(input_path)

        # Calculate chunk boundaries aligned to keyframes
        chunks = []
        chunk_index = 0
        current_time = 0.0

        while current_time < duration:
            # Find next keyframe after current_time + chunk_duration
            target_time = current_time + self.chunk_duration
            chunk_end_time = target_time

            # Align to nearest keyframe
            for kf in keyframes:
                if kf > current_time and kf <= target_time + 1.0:  # 1s tolerance
                    chunk_end_time = kf
                    break

            # Ensure we don't exceed video duration
            chunk_end_time = min(chunk_end_time, duration)

            if chunk_end_time <= current_time:
                # No more keyframes, use remaining duration
                chunk_end_time = duration

            chunk_duration = chunk_end_time - current_time
            if chunk_duration < 0.5:  # Skip very short chunks
                break

            # Extract chunk
            chunk_filename = f"chunk_{chunk_index:06d}.mp4"
            chunk_path = os.path.join(output_dir, chunk_filename)

            cmd = [
                self.ffmpeg_path,
                "-y",
                "-ss", str(current_time),
                "-i", input_path,
                "-t", str(chunk_duration),
                "-c", "copy",  # Copy streams without re-encoding
                "-avoid_negative_ts", "make_zero",
                chunk_path,
            ]

            subprocess.run(cmd, check=True, capture_output=True)

            chunks.append({
                "index": chunk_index,
                "filename": chunk_filename,
                "start_time": current_time,
                "end_time": chunk_end_time,
                "duration": chunk_duration,
                "s3_key": f"chunks/{video_id}/{chunk_filename}",
            })

            current_time = chunk_end_time
            chunk_index += 1

        return chunks

    def upload_chunks(
        self,
        chunks: list[dict[str, Any]],
        local_dir: str,
        video_id: str,
    ) -> list[dict[str, Any]]:
        """Upload chunks to S3.

        Args:
            chunks: List of chunk metadata
            local_dir: Local directory containing chunks
            video_id: Video ID

        Returns:
            Updated chunks with S3 keys
        """
        for chunk in chunks:
            local_path = os.path.join(local_dir, chunk["filename"])
            s3_key = chunk["s3_key"]

            # Upload to S3
            s3_service.upload_file(
                local_path,
                s3_key,
                bucket=s3_service.landing_bucket,
                content_type="video/mp4",
            )

        return chunks

    def create_chunk_manifest(
        self,
        chunks: list[dict[str, Any]],
        output_path: str,
    ) -> str:
        """Create manifest file with chunk metadata.

        Args:
            chunks: List of chunk metadata
            output_path: Path to save manifest

        Returns:
            Path to manifest file
        """
        manifest = {
            "chunks": chunks,
            "total_chunks": len(chunks),
            "total_duration": sum(c["duration"] for c in chunks),
        }

        with open(output_path, "w") as f:
            json.dump(manifest, f, indent=2)

        return output_path

    def process_video(
        self,
        video_id: str,
        s3_key: str,
        work_dir: str | None = None,
    ) -> dict[str, Any]:
        """Process video: download, split into chunks, upload.

        Args:
            video_id: Video ID
            s3_key: S3 key of source video
            work_dir: Working directory (creates temp if None)

        Returns:
            Chunk manifest metadata
        """
        if work_dir is None:
            work_dir = tempfile.mkdtemp(prefix=f"chunker_{video_id}_")

        try:
            # Download source video
            source_path = os.path.join(work_dir, "source.mp4")
            s3_service.download_file(s3_key, source_path)

            # Split into chunks
            chunks_dir = os.path.join(work_dir, "chunks")
            chunks = self.split_video(source_path, chunks_dir, video_id)

            # Upload chunks to S3
            chunks = self.upload_chunks(chunks, chunks_dir, video_id)

            # Create manifest
            manifest_path = os.path.join(work_dir, "chunk_manifest.json")
            self.create_chunk_manifest(chunks, manifest_path)

            # Upload manifest to S3
            manifest_s3_key = f"chunks/{video_id}/manifest.json"
            s3_service.upload_file(
                manifest_path,
                manifest_s3_key,
                bucket=s3_service.landing_bucket,
                content_type="application/json",
            )

            return {
                "video_id": video_id,
                "chunks": chunks,
                "manifest_s3_key": manifest_s3_key,
                "total_chunks": len(chunks),
                "total_duration": sum(c["duration"] for c in chunks),
            }

        finally:
            # Cleanup
            if os.path.exists(work_dir) and work_dir.startswith(tempfile.gettempdir()):
                import shutil
                shutil.rmtree(work_dir, ignore_errors=True)


# Singleton instance
chunker = VideoChunker()

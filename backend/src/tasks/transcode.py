"""Video transcoding tasks using FFmpeg."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from celery import shared_task

from src.core.config import settings
from src.services.s3 import s3_service

# Quality presets for transcoding
QUALITY_PRESETS = {
    "360p": {
        "width": 640,
        "height": 360,
        "bitrate": "800k",
        "maxrate": "856k",
        "bufsize": "1200k",
        "audio_bitrate": "96k",
    },
    "720p": {
        "width": 1280,
        "height": 720,
        "bitrate": "2500k",
        "maxrate": "2675k",
        "bufsize": "3750k",
        "audio_bitrate": "128k",
    },
    "1080p": {
        "width": 1920,
        "height": 1080,
        "bitrate": "5000k",
        "maxrate": "5350k",
        "bufsize": "7500k",
        "audio_bitrate": "192k",
    },
}


def get_video_info(file_path: str) -> dict[str, Any]:
    """Get video metadata using ffprobe."""
    cmd = [
        settings.ffprobe_path,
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
    }


def extract_thumbnail(
    input_path: str,
    output_path: str,
    time_offset: int = 5,
) -> None:
    """Extract a thumbnail from the video."""
    cmd = [
        settings.ffmpeg_path,
        "-y",
        "-ss", str(time_offset),
        "-i", input_path,
        "-vframes", "1",
        "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
        "-q:v", "2",
        output_path,
    ]

    subprocess.run(cmd, check=True, capture_output=True)


def transcode_to_hls(
    input_path: str,
    output_dir: str,
    quality: str,
    preset: dict[str, Any],
) -> str:
    """Transcode video to HLS format at specified quality."""
    output_path = os.path.join(output_dir, quality)
    os.makedirs(output_path, exist_ok=True)

    playlist_path = os.path.join(output_path, "playlist.m3u8")
    segment_pattern = os.path.join(output_path, "segment_%03d.ts")

    cmd = [
        settings.ffmpeg_path,
        "-y",
        "-i", input_path,
        # Video settings
        "-vf", f"scale={preset['width']}:{preset['height']}:force_original_aspect_ratio=decrease,pad={preset['width']}:{preset['height']}:(ow-iw)/2:(oh-ih)/2",
        "-c:v", "libx264",
        "-preset", "medium",
        "-profile:v", "main",
        "-level:v", "4.0",
        "-b:v", preset["bitrate"],
        "-maxrate", preset["maxrate"],
        "-bufsize", preset["bufsize"],
        # Audio settings
        "-c:a", "aac",
        "-b:a", preset["audio_bitrate"],
        "-ac", "2",
        # HLS settings
        "-f", "hls",
        "-hls_time", "6",
        "-hls_playlist_type", "vod",
        "-hls_segment_filename", segment_pattern,
        playlist_path,
    ]

    subprocess.run(cmd, check=True, capture_output=True)

    return playlist_path


def create_master_manifest(
    output_dir: str,
    qualities: list[str],
) -> str:
    """Create a master HLS manifest."""
    manifest_path = os.path.join(output_dir, "manifest.m3u8")

    lines = ["#EXTM3U", "#EXT-X-VERSION:3"]

    for quality in qualities:
        preset = QUALITY_PRESETS[quality]
        bandwidth = int(preset["bitrate"].replace("k", "000"))
        resolution = f"{preset['width']}x{preset['height']}"

        lines.append(
            f'#EXT-X-STREAM-INF:BANDWIDTH={bandwidth},RESOLUTION={resolution}'
        )
        lines.append(f"{quality}/playlist.m3u8")

    with open(manifest_path, "w") as f:
        f.write("\n".join(lines))

    return manifest_path


@shared_task(bind=True, max_retries=3)
def process_video(self, video_id: str, s3_key: str) -> dict[str, Any]:
    """Process a video: transcode to HLS and extract thumbnail.

    Args:
        video_id: The video ID
        s3_key: The S3 key of the source video

    Returns:
        Processing results including output keys
    """
    from src.core.database import AsyncSessionLocal
    from src.models import Video, VideoQuality, VideoStatus
    import asyncio

    async def update_status(status: str, error: str | None = None) -> None:
        async with AsyncSessionLocal() as session:
            video = await session.get(Video, video_id)
            if video:
                video.status = status
                if error:
                    video.error_message = error
                await session.commit()

    # Create temp directory for processing
    work_dir = tempfile.mkdtemp(prefix=f"pvsp_{video_id}_")

    try:
        # Update status to processing
        asyncio.run(update_status(VideoStatus.PROCESSING.value))

        # Download source video
        source_path = os.path.join(work_dir, "source")
        s3_service.download_file(s3_key, source_path)

        # Get video info
        video_info = get_video_info(source_path)

        # Determine which qualities to encode based on source resolution
        source_height = video_info["height"]
        qualities_to_encode = []
        for quality in settings.video_qualities:
            preset = QUALITY_PRESETS.get(quality)
            if preset and preset["height"] <= source_height:
                qualities_to_encode.append(quality)

        if not qualities_to_encode:
            qualities_to_encode = ["360p"]  # Always encode at least 360p

        output_dir = os.path.join(work_dir, "output")
        os.makedirs(output_dir, exist_ok=True)

        # Transcode to each quality
        quality_results = []
        for quality in qualities_to_encode:
            preset = QUALITY_PRESETS[quality]
            transcode_to_hls(source_path, output_dir, quality, preset)

            quality_results.append({
                "quality": quality,
                "width": preset["width"],
                "height": preset["height"],
                "bitrate": int(preset["bitrate"].replace("k", "")),
            })

        # Create master manifest
        create_master_manifest(output_dir, qualities_to_encode)

        # Extract thumbnail
        thumbnail_path = os.path.join(work_dir, "thumbnail.jpg")
        thumbnail_time = min(5, video_info["duration"] // 4) if video_info["duration"] > 0 else 0
        extract_thumbnail(source_path, thumbnail_path, thumbnail_time)

        # Upload outputs to S3
        output_prefix = f"videos/{video_id}"

        # Upload HLS files
        for root, dirs, files in os.walk(output_dir):
            for file in files:
                local_path = os.path.join(root, file)
                relative_path = os.path.relpath(local_path, output_dir)
                s3_key_output = f"{output_prefix}/{relative_path}".replace("\\", "/")

                content_type = "application/vnd.apple.mpegurl" if file.endswith(".m3u8") else "video/MP2T"
                s3_service.upload_file(
                    local_path,
                    s3_key_output,
                    bucket=s3_service.output_bucket,
                    content_type=content_type,
                )

        # Upload thumbnail
        thumbnail_key = f"{output_prefix}/thumbnail.jpg"
        s3_service.upload_file(
            thumbnail_path,
            thumbnail_key,
            bucket=s3_service.output_bucket,
            content_type="image/jpeg",
        )

        # Update database with results
        async def save_results() -> None:
            async with AsyncSessionLocal() as session:
                video = await session.get(Video, video_id)
                if video:
                    video.status = VideoStatus.READY.value
                    video.duration = video_info["duration"]
                    video.width = video_info["width"]
                    video.height = video_info["height"]
                    video.manifest_key = f"{output_prefix}/manifest.m3u8"
                    video.thumbnail_key = thumbnail_key

                    # Add quality records
                    for qr in quality_results:
                        vq = VideoQuality(
                            video_id=video_id,
                            quality=qr["quality"],
                            width=qr["width"],
                            height=qr["height"],
                            bitrate=qr["bitrate"],
                            s3_key=f"{output_prefix}/{qr['quality']}/playlist.m3u8",
                        )
                        session.add(vq)

                    await session.commit()

        asyncio.run(save_results())

        # Delete source file from landing bucket
        s3_service.delete_file(s3_key)

        return {
            "video_id": video_id,
            "status": "ready",
            "duration": video_info["duration"],
            "qualities": qualities_to_encode,
            "manifest_key": f"{output_prefix}/manifest.m3u8",
            "thumbnail_key": thumbnail_key,
        }

    except Exception as e:
        # Update status to failed
        asyncio.run(update_status(VideoStatus.FAILED.value, str(e)))

        # Retry on transient errors
        raise self.retry(exc=e, countdown=60)

    finally:
        # Clean up temp directory
        if os.path.exists(work_dir):
            shutil.rmtree(work_dir)

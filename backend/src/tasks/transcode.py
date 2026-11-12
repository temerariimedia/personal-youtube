"""Video transcoding tasks using FFmpeg.

Supports both traditional monolithic transcoding and distributed chunk-based transcoding.
"""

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
from src.services.transcode.analyzer import analyzer
from src.services.transcode.chunker import chunker
from src.services.transcode.stitcher import stitcher
from src.services.transcode.worker_pool import WorkerPool, WorkerType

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


def get_video_info(input_source: str) -> dict[str, Any]:
    """Get video metadata using ffprobe.
    
    Supports both local file paths and S3 HTTP URLs for streaming.
    
    Args:
        input_source: Local file path or S3 presigned URL
        
    Returns:
        Video metadata dictionary
    """
    cmd = [
        settings.ffprobe_path,
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        input_source,  # Can be file path or HTTP URL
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
    input_source: str,
    output_path: str,
    time_offset: int = 5,
) -> None:
    """Extract a thumbnail from the video.
    
    Supports both local file paths and S3 HTTP URLs for streaming.
    
    Args:
        input_source: Local file path or S3 presigned URL
        output_path: Path to save thumbnail
        time_offset: Time offset in seconds
    """
    cmd = [
        settings.ffmpeg_path,
        "-y",
        "-ss", str(time_offset),
        "-i", input_source,  # Can be file path or HTTP URL
        "-vframes", "1",
        "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
        "-q:v", "2",
        output_path,
    ]

    subprocess.run(cmd, check=True, capture_output=True)


def transcode_to_hls(
    input_source: str,
    output_dir: str,
    quality: str,
    preset: dict[str, Any],
) -> str:
    """Transcode video to HLS format at specified quality.
    
    Supports both local file paths and S3 HTTP URLs for streaming.
    FFmpeg can stream directly from HTTP URLs, eliminating the need
    to download large files before processing.
    
    Args:
        input_source: Local file path or S3 presigned URL
        output_dir: Directory for output files
        quality: Quality level (360p, 720p, etc.)
        preset: Encoding preset dictionary
        
    Returns:
        Path to generated playlist file
    """
    output_path = os.path.join(output_dir, quality)
    os.makedirs(output_path, exist_ok=True)

    playlist_path = os.path.join(output_path, "playlist.m3u8")
    segment_pattern = os.path.join(output_path, "segment_%03d.ts")

    cmd = [
        settings.ffmpeg_path,
        "-y",
        "-i", input_source,  # Can be file path or HTTP URL - FFmpeg streams automatically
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
def process_video(
    self,
    video_id: str,
    s3_key: str,
    use_distributed: bool = True,
) -> dict[str, Any]:
    """Process a video: transcode to HLS and extract thumbnail.

    Supports both distributed chunk-based transcoding and traditional monolithic transcoding.

    Args:
        video_id: The video ID
        s3_key: The S3 key of the source video
        use_distributed: Whether to use distributed transcoding (default: True)

    Returns:
        Processing results including output keys
    """
    if use_distributed:
        return distributed_process_video(self, video_id, s3_key)
    else:
        return monolithic_process_video(self, video_id, s3_key)


def distributed_process_video(
    task_instance: Any,
    video_id: str,
    s3_key: str,
) -> dict[str, Any]:
    """Process video using distributed chunk-based transcoding.

    Args:
        task_instance: Celery task instance for retries
        video_id: Video ID
        s3_key: S3 key of source video

    Returns:
        Processing results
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

    work_dir = tempfile.mkdtemp(prefix=f"pvsp_dist_{video_id}_")

    try:
        # Update status to processing
        asyncio.run(update_status(VideoStatus.PROCESSING.value))

        # Step 1: Generate presigned URL and stream from S3 (no download)
        s3_url = s3_service.generate_presigned_url(
            s3_key,
            bucket=s3_service.landing_bucket,
            expires_in=7200,  # 2 hours
        )

        # For complexity analysis, we still need local file (or implement streaming analysis)
        # For now, download only for analysis, then use streaming for transcoding
        source_path = os.path.join(work_dir, "source.mp4")
        s3_service.download_file(s3_key, source_path)

        # Analyze video complexity for per-title encoding
        complexity = analyzer.analyze_complexity(source_path)
        video_info = analyzer._get_video_info(source_path)
        
        # Clean up downloaded file - we'll stream from S3 for transcoding
        os.remove(source_path)

        # Step 2: Split video into chunks
        chunk_result = chunker.process_video(video_id, s3_key, work_dir)
        chunks = chunk_result["chunks"]

        # Step 3: Determine quality ladder and optimize bitrates
        source_resolution = (video_info["width"], video_info["height"])
        qualities_to_encode = analyzer.determine_quality_ladder(
            source_resolution,
            complexity,
        )

        # Calculate optimized presets
        optimized_presets = analyzer.calculate_optimal_bitrates(
            complexity,
            QUALITY_PRESETS,
        )

        # Step 4: Submit chunk jobs to distributed workers
        worker_pool = WorkerPool(WorkerType.LAMBDA)
        quality_job_results = {}

        for quality in qualities_to_encode:
            preset = optimized_presets.get(quality, QUALITY_PRESETS[quality])
            jobs = worker_pool.submit_chunk_jobs(
                video_id,
                chunks,
                quality,
                preset,
            )
            quality_job_results[quality] = jobs

        # Step 5: Wait for jobs to complete (in production, use async polling)
        completed_results = {}
        for quality, jobs in quality_job_results.items():
            completed = worker_pool.wait_for_jobs(jobs)
            completed_results[quality] = completed

        # Step 6: Stitch chunks for each quality
        stitched_result = stitcher.process_all_qualities(
            video_id,
            completed_results,
            work_dir,
        )

        # Step 7: Extract thumbnail
        thumbnail_path = os.path.join(work_dir, "thumbnail.jpg")
        thumbnail_time = min(5, video_info["duration"] // 4) if video_info["duration"] > 0 else 0
        extract_thumbnail(source_path, thumbnail_path, thumbnail_time)

        # Upload thumbnail
        thumbnail_key = f"videos/{video_id}/thumbnail.jpg"
        s3_service.upload_file(
            thumbnail_path,
            thumbnail_key,
            bucket=s3_service.output_bucket,
            content_type="image/jpeg",
        )

        # Step 8: Update database
        async def save_results() -> None:
            async with AsyncSessionLocal() as session:
                video = await session.get(Video, video_id)
                if video:
                    video.status = VideoStatus.READY.value
                    video.duration = video_info["duration"]
                    video.width = video_info["width"]
                    video.height = video_info["height"]
                    video.manifest_key = stitched_result["master_manifest_s3_key"]
                    video.thumbnail_key = thumbnail_key

                    # Add quality records
                    for quality, stitched in stitched_result["qualities"].items():
                        preset = optimized_presets.get(quality, QUALITY_PRESETS[quality])
                        vq = VideoQuality(
                            video_id=video_id,
                            quality=quality,
                            width=preset["width"],
                            height=preset["height"],
                            bitrate=int(preset["bitrate"].replace("k", "")),
                            s3_key=stitched["playlist_s3_key"],
                        )
                        session.add(vq)

                    await session.commit()

        asyncio.run(save_results())

        # Delete source file
        s3_service.delete_file(s3_key)

        return {
            "video_id": video_id,
            "status": "ready",
            "duration": video_info["duration"],
            "qualities": qualities_to_encode,
            "manifest_key": stitched_result["master_manifest_s3_key"],
            "thumbnail_key": thumbnail_key,
            "complexity_score": complexity["complexity_score"],
            "optimization_savings": sum(
                float(preset.get("optimization_savings", "0%").replace("%", ""))
                for preset in optimized_presets.values()
            ) / len(optimized_presets) if optimized_presets else 0,
        }

    except Exception as e:
        asyncio.run(update_status(VideoStatus.FAILED.value, str(e)))
        raise task_instance.retry(exc=e, countdown=60)

    finally:
        if os.path.exists(work_dir):
            shutil.rmtree(work_dir)


def monolithic_process_video(
    task_instance: Any,
    video_id: str,
    s3_key: str,
) -> dict[str, Any]:
    """Process video using traditional monolithic transcoding (backward compatibility).

    Args:
        task_instance: Celery task instance
        video_id: Video ID
        s3_key: S3 key of source video

    Returns:
        Processing results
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

    work_dir = tempfile.mkdtemp(prefix=f"pvsp_{video_id}_")

    try:
        asyncio.run(update_status(VideoStatus.PROCESSING.value))

        # Generate presigned S3 URL for streaming (no download required)
        s3_url = s3_service.generate_presigned_url(
            s3_key,
            bucket=s3_service.landing_bucket,
            expires_in=7200,  # 2 hours should be enough for transcoding
        )

        # Stream directly from S3 URL - no local download needed
        video_info = get_video_info(s3_url)

        source_height = video_info["height"]
        qualities_to_encode = []
        for quality in settings.video_qualities:
            preset = QUALITY_PRESETS.get(quality)
            if preset and preset["height"] <= source_height:
                qualities_to_encode.append(quality)

        if not qualities_to_encode:
            qualities_to_encode = ["360p"]

        output_dir = os.path.join(work_dir, "output")
        os.makedirs(output_dir, exist_ok=True)

        quality_results = []
        for quality in qualities_to_encode:
            preset = QUALITY_PRESETS[quality]
            # Stream from S3 URL instead of local file
            transcode_to_hls(s3_url, output_dir, quality, preset)

            quality_results.append({
                "quality": quality,
                "width": preset["width"],
                "height": preset["height"],
                "bitrate": int(preset["bitrate"].replace("k", "")),
            })

        create_master_manifest(output_dir, qualities_to_encode)

        thumbnail_path = os.path.join(work_dir, "thumbnail.jpg")
        thumbnail_time = min(5, video_info["duration"] // 4) if video_info["duration"] > 0 else 0
        # Stream from S3 URL for thumbnail extraction
        extract_thumbnail(s3_url, thumbnail_path, thumbnail_time)

        output_prefix = f"videos/{video_id}"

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

        thumbnail_key = f"{output_prefix}/thumbnail.jpg"
        s3_service.upload_file(
            thumbnail_path,
            thumbnail_key,
            bucket=s3_service.output_bucket,
            content_type="image/jpeg",
        )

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
        asyncio.run(update_status(VideoStatus.FAILED.value, str(e)))
        raise task_instance.retry(exc=e, countdown=60)

    finally:
        if os.path.exists(work_dir):
            shutil.rmtree(work_dir)


@shared_task(bind=True, max_retries=3)
def process_chunk(self, payload: dict[str, Any]) -> dict[str, Any]:
    """Process a single video chunk (for distributed workers).

    Args:
        payload: Chunk processing payload with video_id, chunk_index, etc.

    Returns:
        Chunk processing result
    """
    video_id = payload["video_id"]
    chunk_index = payload["chunk_index"]
    chunk_s3_key = payload["chunk_s3_key"]
    quality = payload["quality"]
    preset = payload["preset"]
    output_s3_prefix = payload["output_s3_prefix"]

    work_dir = tempfile.mkdtemp(prefix=f"chunk_{video_id}_{chunk_index}_")

    try:
        # Download chunk
        chunk_path = os.path.join(work_dir, "chunk.mp4")
        s3_service.download_file(chunk_s3_key, chunk_path)

        # Transcode chunk to target quality
        output_dir = os.path.join(work_dir, "output")
        os.makedirs(output_dir, exist_ok=True)

        playlist_path = transcode_to_hls(chunk_path, output_dir, quality, preset)

        # Upload transcoded chunk segments
        result_s3_key = f"{output_s3_prefix}/chunk_{chunk_index:06d}.ts"

        # Find the first TS segment (simplified - in production, handle all segments)
        for root, dirs, files in os.walk(output_dir):
            for file in files:
                if file.endswith(".ts"):
                    local_path = os.path.join(root, file)
                    s3_service.upload_file(
                        local_path,
                        result_s3_key,
                        bucket=s3_service.output_bucket,
                        content_type="video/MP2T",
                    )
                    break

        return {
            "chunk_index": chunk_index,
            "status": "completed",
            "result_s3_key": result_s3_key,
        }

    finally:
        if os.path.exists(work_dir):
            shutil.rmtree(work_dir)

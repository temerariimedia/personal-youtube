"""Upload service - business logic for video uploads."""

from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.constants import ALLOWED_VIDEO_CONTENT_TYPES, CHUNK_SIZE
from src.core.utils import slugify
from src.models import Video, VideoStatus
from src.schemas.video import (
    UploadCompleteRequest,
    UploadCompleteResponse,
    UploadInitiateRequest,
    UploadInitiateResponse,
)
from src.services.s3 import s3_service
from src.tasks.transcode import process_video

# Store active uploads in memory (in production, use Redis)
_active_uploads: dict[str, dict] = {}


def validate_content_type(content_type: str) -> bool:
    """Check if content type is allowed."""
    return content_type in ALLOWED_VIDEO_CONTENT_TYPES


async def initiate_upload(
    db: AsyncSession, data: UploadInitiateRequest
) -> UploadInitiateResponse:
    """Initiate a chunked upload."""
    video_id = str(uuid4())
    s3_key = f"uploads/{video_id}/{data.filename}"

    video = Video(
        id=video_id,
        title=data.filename,
        slug=f"video-{video_id[:8]}",
        original_filename=data.filename,
        s3_key=s3_key,
        file_size=data.file_size,
        status=VideoStatus.UPLOADING.value,
    )

    db.add(video)
    await db.commit()

    upload_id = s3_service.create_multipart_upload(s3_key, data.content_type)
    total_chunks = (data.file_size + CHUNK_SIZE - 1) // CHUNK_SIZE

    _active_uploads[upload_id] = {
        "video_id": video_id,
        "s3_key": s3_key,
        "total_chunks": total_chunks,
        "uploaded_parts": [],
        "content_type": data.content_type,
    }

    return UploadInitiateResponse(
        upload_id=upload_id,
        video_id=video_id,
        chunk_size=CHUNK_SIZE,
        total_chunks=total_chunks,
    )


def get_upload_info(upload_id: str) -> dict | None:
    """Get upload info by ID."""
    return _active_uploads.get(upload_id)


async def get_chunk_upload_url(
    upload_id: str,
    chunk_number: int,
) -> str:
    """Get presigned URL for direct S3 chunk upload.
    
    Args:
        upload_id: Upload ID
        chunk_number: Chunk number (1-indexed)
        
    Returns:
        Presigned S3 URL for uploading the chunk
    """
    upload_info = _active_uploads[upload_id]
    s3_key = upload_info["s3_key"]
    
    # Generate presigned URL for multipart upload part
    url = s3_service.generate_presigned_upload_url(
        key=s3_key,
        upload_id=upload_id,
        part_number=chunk_number,
        expires_in=3600,  # 1 hour expiration
    )
    
    return url


async def report_chunk_upload(
    upload_id: str,
    chunk_number: int,
    etag: str,
) -> dict:
    """Report chunk upload completion with ETag from direct S3 upload.
    
    Args:
        upload_id: Upload ID
        chunk_number: Chunk number (1-indexed)
        etag: ETag returned from S3 upload
        
    Returns:
        Upload status
    """
    upload_info = _active_uploads[upload_id]
    
    # Store part ETag for multipart completion
    upload_info["uploaded_parts"].append({
        "PartNumber": chunk_number,
        "ETag": etag,
    })
    
    return {
        "success": True,
        "chunk_number": chunk_number,
        "uploaded_chunks": len(upload_info["uploaded_parts"]),
        "total_chunks": upload_info["total_chunks"],
    }


async def upload_chunk(
    upload_id: str, chunk_number: int, chunk_data: bytes
) -> dict:
    """Upload a chunk to S3 via proxy (DEPRECATED).
    
    This method is kept for backward compatibility but should be replaced
    with direct-to-S3 uploads using get_chunk_upload_url.
    """
    upload_info = _active_uploads[upload_id]
    s3_key = upload_info["s3_key"]

    response = s3_service.client.upload_part(
        Bucket=s3_service.landing_bucket,
        Key=s3_key,
        UploadId=upload_id,
        PartNumber=chunk_number,
        Body=chunk_data,
    )

    upload_info["uploaded_parts"].append({
        "PartNumber": chunk_number,
        "ETag": response["ETag"],
    })

    return {
        "success": True,
        "chunk_number": chunk_number,
        "uploaded_chunks": len(upload_info["uploaded_parts"]),
        "total_chunks": upload_info["total_chunks"],
    }


async def complete_upload(
    db: AsyncSession, upload_id: str, data: UploadCompleteRequest
) -> UploadCompleteResponse:
    """Complete the upload and start processing."""
    upload_info = _active_uploads[upload_id]

    parts = sorted(upload_info["uploaded_parts"], key=lambda p: p["PartNumber"])

    s3_service.complete_multipart_upload(
        upload_info["s3_key"],
        upload_id,
        parts,
    )

    video_id = upload_info["video_id"]
    video = await db.get(Video, video_id)

    if video:
        video.title = data.title
        video.slug = f"{slugify(data.title)}-{video_id[:8]}"
        video.description = data.description
        video.status = VideoStatus.PENDING.value
        await db.commit()

    del _active_uploads[upload_id]

    process_video.delay(video_id, upload_info["s3_key"])

    return UploadCompleteResponse(
        success=True,
        video_id=video_id,
        status=VideoStatus.PENDING.value,
    )


async def abort_upload(db: AsyncSession, upload_id: str) -> None:
    """Abort an upload."""
    upload_info = _active_uploads[upload_id]

    s3_service.abort_multipart_upload(upload_info["s3_key"], upload_id)

    video = await db.get(Video, upload_info["video_id"])
    if video:
        await db.delete(video)
        await db.commit()

    del _active_uploads[upload_id]

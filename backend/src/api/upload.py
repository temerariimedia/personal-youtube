"""Upload API endpoints - thin routes that delegate to services."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import AdminDep
from src.core.database import get_db
from src.schemas.video import (
    UploadChunkCompleteRequest,
    UploadChunkCompleteRequest,
    UploadCompleteRequest,
    UploadCompleteResponse,
    UploadInitiateRequest,
    UploadInitiateResponse,
)
from src.services import upload as upload_service

router = APIRouter()


@router.post("/initiate", response_model=UploadInitiateResponse)
async def initiate_upload(
    data: UploadInitiateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: AdminDep,
) -> UploadInitiateResponse:
    """Initiate a chunked upload (admin only)."""
    if not upload_service.validate_content_type(data.content_type):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported content type",
        )

    return await upload_service.initiate_upload(db, data)


@router.get("/{upload_id}/chunk/{chunk_number}/url")
async def get_chunk_upload_url(
    upload_id: str,
    chunk_number: int,
    admin: AdminDep,
) -> dict:
    """Get presigned URL for direct S3 chunk upload (admin only).
    
    Returns a presigned URL that the client can use to upload the chunk
    directly to S3, avoiding the upload proxy anti-pattern.
    """
    upload_info = upload_service.get_upload_info(upload_id)

    if not upload_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found or expired",
        )

    if chunk_number < 1 or chunk_number > upload_info["total_chunks"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid chunk number. Must be 1-{upload_info['total_chunks']}",
        )

    url = await upload_service.get_chunk_upload_url(upload_id, chunk_number)
    return {"url": url, "chunk_number": chunk_number}


@router.post("/{upload_id}/chunk/{chunk_number}/complete")
async def report_chunk_upload(
    upload_id: str,
    chunk_number: int,
    data: UploadChunkCompleteRequest,
    admin: AdminDep,
) -> dict:
    """Report chunk upload completion with ETag (admin only).
    
    Called after client uploads chunk directly to S3 to track the ETag.
    """
    upload_info = upload_service.get_upload_info(upload_id)

    if not upload_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found or expired",
        )

    return await upload_service.report_chunk_upload(upload_id, chunk_number, data.etag)


@router.get("/{upload_id}/chunk/{chunk_number}/url")
async def get_chunk_upload_url(
    upload_id: str,
    chunk_number: int,
    admin: AdminDep,
) -> dict:
    """Get presigned URL for direct chunk upload (admin only)."""
    upload_info = upload_service.get_upload_info(upload_id)

    if not upload_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found or expired",
        )

    if chunk_number < 1 or chunk_number > upload_info["total_chunks"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid chunk number. Must be 1-{upload_info['total_chunks']}",
        )

    url = await upload_service.get_chunk_upload_url(upload_id, chunk_number)
    return {"url": url, "chunk_number": chunk_number}


@router.post("/{upload_id}/chunk/{chunk_number}/complete")
async def complete_chunk_upload(
    upload_id: str,
    chunk_number: int,
    data: UploadChunkCompleteRequest,
    admin: AdminDep,
) -> dict:
    """Report chunk upload completion (admin only)."""
    upload_info = upload_service.get_upload_info(upload_id)

    if not upload_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found or expired",
        )

    return await upload_service.report_chunk_upload(upload_id, chunk_number, data.etag)


@router.post("/{upload_id}/complete", response_model=UploadCompleteResponse)
async def complete_upload(
    upload_id: str,
    data: UploadCompleteRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: AdminDep,
) -> UploadCompleteResponse:
    """Complete the upload and start processing (admin only)."""
    upload_info = upload_service.get_upload_info(upload_id)

    if not upload_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found or expired",
        )

    if len(upload_info["uploaded_parts"]) != upload_info["total_chunks"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing chunks",
        )

    return await upload_service.complete_upload(db, upload_id, data)


@router.delete("/{upload_id}")
async def abort_upload(
    upload_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: AdminDep,
) -> dict:
    """Abort an upload (admin only)."""
    upload_info = upload_service.get_upload_info(upload_id)

    if not upload_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found",
        )

    await upload_service.abort_upload(db, upload_id)
    return {"success": True}

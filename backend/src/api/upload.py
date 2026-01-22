"""Upload API endpoints - thin routes that delegate to services."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import AdminDep
from src.core.database import get_db
from src.schemas.video import (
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


@router.post("/{upload_id}/chunk/{chunk_number}")
async def upload_chunk(
    upload_id: str,
    chunk_number: int,
    chunk: UploadFile,
    admin: AdminDep,
) -> dict:
    """Upload a chunk (admin only)."""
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

    chunk_data = await chunk.read()
    return await upload_service.upload_chunk(upload_id, chunk_number, chunk_data)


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

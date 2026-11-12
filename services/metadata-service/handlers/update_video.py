"""Update video handler."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.database import AsyncSessionLocal
from src.core.utils import slugify
from src.models import Video, Tag
from services.shared.grpc_clients import grpc_clients

# Import generated proto code
sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
from proto.generated import metadata_pb2


async def handle_update_video(
    request: metadata_pb2.UpdateVideoRequest,
    context,
) -> metadata_pb2.UpdateVideoResponse:
    """Handle UpdateVideo RPC.
    
    Args:
        request: Update video request
        context: gRPC context
        
    Returns:
        Update video response
    """
    async with AsyncSessionLocal() as db:
        video = await db.get(Video, request.video_id)
        
        if not video:
            raise KeyError(f"Video {request.video_id} not found")
        
        # Update video fields
        if request.title:
            video.title = request.title
            video.slug = f"{slugify(request.title)}-{video.id[:8]}"
        
        if request.description is not None:
            video.description = request.description
        
        if request.tags:
            # Update tags
            tag_names = list(request.tags)
            tags = []
            for tag_name in tag_names:
                tag = await db.execute(
                    select(Tag).where(Tag.name == tag_name)
                )
                tag = tag.scalar_one_or_none()
                if not tag:
                    tag = Tag(name=tag_name, slug=slugify(tag_name))
                    db.add(tag)
                tags.append(tag)
            video.tags = tags
        
        if request.is_public is not None:
            video.is_public = request.is_public
        
        await db.commit()
        await db.refresh(video)
        
        # Index in search service
        try:
            search_client = grpc_clients.get_search_client()
            sys.path.insert(0, str(Path(__file__).parent.parent / "proto" / "generated"))
            from proto.generated import search_pb2
            
            await search_client.IndexVideo(
                search_pb2.IndexVideoRequest(
                    video_id=video.id,
                    title=video.title,
                    description=video.description or "",
                    tags=[tag.name for tag in video.tags],
                    metadata={
                        "slug": video.slug,
                        "status": video.status,
                        "is_public": str(video.is_public),
                        "view_count": str(video.view_count or 0),
                        "duration": str(video.duration or 0),
                        "width": "0",
                        "height": "0",
                    },
                )
            )
        except Exception as e:
            # Log error but don't fail the update
            import logging
            logging.error(f"Failed to index video in search: {e}")
        
        # Convert to proto Video message
        video_proto = metadata_pb2.Video(
            id=video.id,
            title=video.title,
            description=video.description or "",
            slug=video.slug,
            tags=[tag.name for tag in video.tags],
            status=video.status,
            is_public=video.is_public,
            view_count=video.view_count or 0,
            duration=video.duration or 0,
            width=0,
            height=0,
            manifest_key=video.manifest_key or "",
            thumbnail_key=video.thumbnail_key or "",
        )
        
        return metadata_pb2.UpdateVideoResponse(video=video_proto)

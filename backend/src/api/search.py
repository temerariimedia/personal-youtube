"""Search API endpoints with vector search support."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.models import Video, VideoStatus
from src.schemas.search import SearchResponse
from src.services.search.elasticsearch_client import es_client
from src.services.search.embeddings import embedding_generator
from src.services.video import video_to_summary

router = APIRouter()


@router.get("/", response_model=SearchResponse)
async def search_videos(
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str = Query(..., min_length=1, description="Search query"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    use_vector: bool = Query(True, description="Use vector search (semantic)"),
) -> SearchResponse:
    """Search videos using hybrid search (keyword + vector).

    Uses Elasticsearch for semantic search with fallback to database.
    """
    # Ensure Elasticsearch index exists
    await es_client.connect()
    await es_client.create_index()

    # Generate query embedding for vector search
    query_embedding = None
    if use_vector:
        query_embedding = embedding_generator.generate_embedding(q)

    # Perform hybrid search
    try:
        search_results = await es_client.hybrid_search(
            query_text=q,
            query_embedding=query_embedding,
            size=per_page * page,  # Get enough results for pagination
            filters={
                "status": VideoStatus.READY.value,
                "is_public": True,
            },
        )

        # Apply pagination
        offset = (page - 1) * per_page
        paginated_results = search_results[offset : offset + per_page]
        total = len(search_results)

        # Fetch full video data from database
        video_ids = [r["video_id"] for r in paginated_results]
        videos = []
        if video_ids:
            from sqlalchemy import select
            from sqlalchemy.orm import selectinload

            query = (
                select(Video)
                .where(Video.id.in_(video_ids))
                .options(selectinload(Video.tags), selectinload(Video.qualities))
            )
            result = await db.execute(query)
            videos_dict = {v.id: v for v in result.scalars().all()}

            # Preserve search result order
            videos = [videos_dict[vid] for vid in video_ids if vid in videos_dict]

        pages = (total + per_page - 1) // per_page if total > 0 else 1

        return SearchResponse(
            query=q,
            results=[video_to_summary(v) for v in videos],
            total=total,
            page=page,
            per_page=per_page,
            pages=pages,
        )

    except Exception as e:
        # Fallback to database search if Elasticsearch fails
        return await _fallback_database_search(db, q, page, per_page)


async def _fallback_database_search(
    db: AsyncSession,
    q: str,
    page: int,
    per_page: int,
) -> SearchResponse:
    """Fallback to database search if Elasticsearch is unavailable."""
    from sqlalchemy import func, or_, select

    search_term = f"%{q}%"

    query = select(Video).where(
        Video.is_public == True,
        Video.status == VideoStatus.READY.value,
        or_(
            Video.title.ilike(search_term),
            Video.description.ilike(search_term),
        ),
    )

    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    pages = (total + per_page - 1) // per_page if total > 0 else 1
    offset = (page - 1) * per_page

    query = (
        query
        .order_by(
            Video.title.ilike(search_term).desc(),
            Video.view_count.desc(),
            Video.created_at.desc(),
        )
        .offset(offset)
        .limit(per_page)
    )

    result = await db.execute(query)
    videos = result.scalars().all()

    return SearchResponse(
        query=q,
        results=[video_to_summary(v) for v in videos],
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )

from typing import List

from pydantic import BaseModel, Field

from src.schemas.video import VideoSummary


class SearchRequest(BaseModel):
    q: str = Field(..., min_length=1)
    page: int = Field(1, ge=1)
    per_page: int = Field(20, ge=1, le=100)


class SearchResponse(BaseModel):
    query: str
    results: List[VideoSummary]
    total: int
    page: int
    per_page: int
    pages: int

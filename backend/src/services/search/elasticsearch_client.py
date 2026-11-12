"""Elasticsearch client for vector search and semantic search."""

from typing import Any

from elasticsearch import AsyncElasticsearch
from elasticsearch.exceptions import NotFoundError

from src.core.config import settings


class ElasticsearchClient:
    """Elasticsearch client for video search."""

    def __init__(self):
        """Initialize Elasticsearch client."""
        self.es_url = getattr(settings, "elasticsearch_url", "http://localhost:9200")
        self.client: AsyncElasticsearch | None = None
        self.index_name = "videos"

    async def connect(self) -> None:
        """Connect to Elasticsearch."""
        if self.client is None:
            self.client = AsyncElasticsearch(
                [self.es_url],
                request_timeout=30,
            )

    async def disconnect(self) -> None:
        """Disconnect from Elasticsearch."""
        if self.client:
            await self.client.close()
            self.client = None

    async def create_index(self) -> None:
        """Create video index with vector mapping."""
        if self.client is None:
            await self.connect()

        index_body = {
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 1,
                "index": {
                    "knn": True,  # Enable k-NN search
                    "knn.algo_param.ef_search": 100,
                },
            },
            "mappings": {
                "properties": {
                    "video_id": {"type": "keyword"},
                    "title": {
                        "type": "text",
                        "fields": {
                            "keyword": {"type": "keyword"},
                            "vector": {
                                "type": "dense_vector",
                                "dims": 384,  # Sentence transformer dimension
                                "index": True,
                                "similarity": "cosine",
                            },
                        },
                    },
                    "description": {
                        "type": "text",
                        "fields": {
                            "vector": {
                                "type": "dense_vector",
                                "dims": 384,
                                "index": True,
                                "similarity": "cosine",
                            },
                        },
                    },
                    "tags": {"type": "keyword"},
                    "slug": {"type": "keyword"},
                    "status": {"type": "keyword"},
                    "is_public": {"type": "boolean"},
                    "published_at": {"type": "date"},
                    "created_at": {"type": "date"},
                    "view_count": {"type": "integer"},
                    "duration": {"type": "integer"},
                    "width": {"type": "integer"},
                    "height": {"type": "integer"},
                },
            },
        }

        try:
            await self.client.indices.create(
                index=self.index_name,
                body=index_body,
            )
        except Exception as e:
            # Index might already exist
            if "resource_already_exists_exception" not in str(e):
                raise

    async def index_video(self, video_data: dict[str, Any]) -> None:
        """Index a video in Elasticsearch.

        Args:
            video_data: Video data with embeddings
        """
        if self.client is None:
            await self.connect()

        doc = {
            "video_id": video_data["video_id"],
            "title": video_data["title"],
            "description": video_data.get("description", ""),
            "tags": video_data.get("tags", []),
            "slug": video_data.get("slug", ""),
            "status": video_data.get("status", "pending"),
            "is_public": video_data.get("is_public", True),
            "published_at": video_data.get("published_at"),
            "created_at": video_data.get("created_at"),
            "view_count": video_data.get("view_count", 0),
            "duration": video_data.get("duration"),
            "width": video_data.get("width"),
            "height": video_data.get("height"),
        }

        # Add vector embeddings if provided
        if "title_embedding" in video_data:
            doc["title"]["vector"] = video_data["title_embedding"]
        if "description_embedding" in video_data:
            doc["description"]["vector"] = video_data["description_embedding"]

        await self.client.index(
            index=self.index_name,
            id=video_data["video_id"],
            document=doc,
        )

    async def delete_video(self, video_id: str) -> None:
        """Delete a video from the index.

        Args:
            video_id: Video ID
        """
        if self.client is None:
            await self.connect()

        try:
            await self.client.delete(index=self.index_name, id=video_id)
        except NotFoundError:
            # Video not in index, ignore
            pass

    async def vector_search(
        self,
        query_embedding: list[float],
        size: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Perform vector similarity search.

        Args:
            query_embedding: Query vector embedding
            size: Number of results to return
            filters: Optional filters (status, is_public, etc.)

        Returns:
            List of search results
        """
        if self.client is None:
            await self.connect()

        # Build query
        must_clauses = []

        # Vector similarity search on title and description
        knn_query = {
            "field": "title.vector",
            "query_vector": query_embedding,
            "k": size,
            "num_candidates": size * 2,
        }

        if filters:
            filter_clauses = []
            if "status" in filters:
                filter_clauses.append({"term": {"status": filters["status"]}})
            if "is_public" in filters:
                filter_clauses.append({"term": {"is_public": filters["is_public"]}})
            if "tags" in filters:
                filter_clauses.append({"terms": {"tags": filters["tags"]}})

            if filter_clauses:
                knn_query["filter"] = {"bool": {"must": filter_clauses}}

        query_body = {
            "knn": knn_query,
            "size": size,
        }

        response = await self.client.search(
            index=self.index_name,
            body=query_body,
        )

        results = []
        for hit in response["hits"]["hits"]:
            results.append({
                "video_id": hit["_source"]["video_id"],
                "title": hit["_source"]["title"],
                "description": hit["_source"].get("description", ""),
                "score": hit["_score"],
                "slug": hit["_source"].get("slug", ""),
            })

        return results

    async def hybrid_search(
        self,
        query_text: str,
        query_embedding: list[float] | None = None,
        size: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Perform hybrid search (keyword + vector).

        Args:
            query_text: Text query
            query_embedding: Optional vector embedding
            size: Number of results
            filters: Optional filters

        Returns:
            List of search results
        """
        if self.client is None:
            await self.connect()

        should_clauses = []

        # Keyword search
        should_clauses.append({
            "multi_match": {
                "query": query_text,
                "fields": ["title^2", "description"],
                "type": "best_fields",
                "fuzziness": "AUTO",
            },
        })

        # Vector search if embedding provided
        if query_embedding:
            should_clauses.append({
                "knn": {
                    "field": "title.vector",
                    "query_vector": query_embedding,
                    "k": size,
                    "num_candidates": size * 2,
                },
            })

        must_clauses = [{"bool": {"should": should_clauses}}]

        # Add filters
        if filters:
            if "status" in filters:
                must_clauses.append({"term": {"status": filters["status"]}})
            if "is_public" in filters:
                must_clauses.append({"term": {"is_public": filters["is_public"]}})
            if "tags" in filters:
                must_clauses.append({"terms": {"tags": filters["tags"]}})

        query_body = {
            "query": {
                "bool": {
                    "must": must_clauses,
                },
            },
            "size": size,
        }

        response = await self.client.search(
            index=self.index_name,
            body=query_body,
        )

        results = []
        for hit in response["hits"]["hits"]:
            results.append({
                "video_id": hit["_source"]["video_id"],
                "title": hit["_source"]["title"],
                "description": hit["_source"].get("description", ""),
                "score": hit["_score"],
                "slug": hit["_source"].get("slug", ""),
            })

        return results

    async def bulk_index(self, videos: list[dict[str, Any]]) -> None:
        """Bulk index multiple videos.

        Args:
            videos: List of video data dictionaries
        """
        if self.client is None:
            await self.connect()

        actions = []
        for video in videos:
            actions.append({
                "_index": self.index_name,
                "_id": video["video_id"],
                "_source": {
                    "video_id": video["video_id"],
                    "title": video["title"],
                    "description": video.get("description", ""),
                    "tags": video.get("tags", []),
                    "slug": video.get("slug", ""),
                    "status": video.get("status", "pending"),
                    "is_public": video.get("is_public", True),
                    "published_at": video.get("published_at"),
                    "created_at": video.get("created_at"),
                    "view_count": video.get("view_count", 0),
                    "duration": video.get("duration"),
                    "width": video.get("width"),
                    "height": video.get("height"),
                    "title.vector": video.get("title_embedding"),
                    "description.vector": video.get("description_embedding"),
                },
            })

        from elasticsearch.helpers import async_bulk

        await async_bulk(self.client, actions)


# Singleton instance
es_client = ElasticsearchClient()

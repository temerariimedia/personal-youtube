"""Elasticsearch client singleton for search service."""

import sys
from pathlib import Path

# Add backend to path for service imports
backend_path = Path(__file__).parent.parent.parent.parent / "backend"
sys.path.insert(0, str(backend_path))

from src.services.search.elasticsearch_client import ElasticsearchClient

# Global ES client instance
_es_client: ElasticsearchClient | None = None


async def get_es_client() -> ElasticsearchClient:
    """Get or create Elasticsearch client singleton.
    
    Returns:
        Elasticsearch client instance
    """
    global _es_client
    
    if _es_client is None:
        _es_client = ElasticsearchClient()
        await _es_client.connect()
        await _es_client.create_index()
    
    return _es_client

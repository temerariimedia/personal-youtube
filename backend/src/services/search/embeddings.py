"""Vector embedding generation for semantic search."""

from typing import Any

# Use sentence-transformers for embeddings
# In production, this could be a separate service or use OpenAI/Cohere APIs
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False


class EmbeddingGenerator:
    """Generates vector embeddings for text."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """Initialize embedding generator.

        Args:
            model_name: Name of the sentence transformer model
        """
        self.model_name = model_name
        self.model: Any = None

        if SENTENCE_TRANSFORMERS_AVAILABLE:
            try:
                self.model = SentenceTransformer(model_name)
            except Exception:
                # Fallback to dummy model if loading fails
                self.model = None

    def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding for a single text.

        Args:
            text: Input text

        Returns:
            Vector embedding (384 dimensions for all-MiniLM-L6-v2)
        """
        if not text:
            # Return zero vector for empty text
            return [0.0] * 384

        if self.model is None:
            # Fallback: return dummy embedding
            # In production, this should use a real embedding service
            return self._dummy_embedding(text)

        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist()

    def generate_embeddings_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts (batch processing).

        Args:
            texts: List of input texts

        Returns:
            List of vector embeddings
        """
        if not texts:
            return []

        if self.model is None:
            return [self._dummy_embedding(text) for text in texts]

        embeddings = self.model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()

    def _dummy_embedding(self, text: str) -> list[float]:
        """Generate a dummy embedding (for testing/fallback).

        Args:
            text: Input text

        Returns:
            Dummy embedding vector
        """
        # Simple hash-based embedding (not semantic, just for structure)
        import hashlib

        hash_obj = hashlib.md5(text.encode())
        hash_bytes = hash_obj.digest()

        # Convert to 384-dim vector by repeating and scaling
        embedding = []
        for i in range(384):
            byte_val = hash_bytes[i % len(hash_bytes)]
            # Normalize to [-1, 1]
            val = (byte_val / 255.0) * 2 - 1
            embedding.append(float(val))

        return embedding

    def generate_video_embeddings(
        self,
        title: str,
        description: str | None = None,
        tags: list[str] | None = None,
    ) -> dict[str, list[float]]:
        """Generate embeddings for video metadata.

        Args:
            title: Video title
            description: Video description (optional)
            tags: Video tags (optional)

        Returns:
            Dictionary with title_embedding and description_embedding
        """
        # Combine title and description for richer context
        title_text = title
        description_text = description or ""

        # Include tags in description for better search
        if tags:
            tags_text = " ".join(tags)
            description_text = f"{description_text} {tags_text}".strip()

        # Generate embeddings
        title_embedding = self.generate_embedding(title_text)
        description_embedding = self.generate_embedding(description_text)

        return {
            "title_embedding": title_embedding,
            "description_embedding": description_embedding,
        }


# Singleton instance
embedding_generator = EmbeddingGenerator()

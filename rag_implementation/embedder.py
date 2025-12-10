"""
Embedding module using sentence-transformers with all-MiniLM-L6-v2.
Creates embeddings for text chunks.
"""

import time
from typing import List, Dict, Any, Optional
import numpy as np

from sentence_transformers import SentenceTransformer


class Embedder:
    """
    Embedder class using sentence-transformers.
    Uses the all-MiniLM-L6-v2 model by default.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """
        Initialize the embedder with the specified model.

        Args:
            model_name: Name of the sentence-transformers model to use.
                       Default is "all-MiniLM-L6-v2" which provides a good
                       balance of speed and quality.
        """
        print(f"Loading embedding model: {model_name}...")
        start_time = time.time()

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.embedding_dimension = self.model.get_sentence_embedding_dimension()

        load_time = time.time() - start_time
        print(f"Model loaded in {load_time:.2f}s")
        print(f"Embedding dimension: {self.embedding_dimension}")

    def embed_text(self, text: str) -> List[float]:
        """
        Create embedding for a single text string.

        Args:
            text: Text to embed

        Returns:
            List of floats representing the embedding vector
        """
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist()

    def embed_texts(self, texts: List[str], batch_size: int = 32) -> List[List[float]]:
        """
        Create embeddings for multiple texts.

        Args:
            texts: List of texts to embed
            batch_size: Batch size for encoding

        Returns:
            List of embedding vectors
        """
        print(f"Embedding {len(texts)} texts...")
        start_time = time.time()

        embeddings = self.model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=len(texts) > 10,
            convert_to_numpy=True
        )

        elapsed = time.time() - start_time
        rate = len(texts) / elapsed if elapsed > 0 else 0
        print(f"Embedded {len(texts)} texts in {elapsed:.2f}s ({rate:.1f} texts/sec)")

        return embeddings.tolist()

    def embed_chunks(
        self,
        chunks: List[Dict[str, Any]],
        text_key: str = "text",
        batch_size: int = 32
    ) -> List[Dict[str, Any]]:
        """
        Add embeddings to chunk dictionaries.

        Args:
            chunks: List of chunk dictionaries
            text_key: Key in chunk dict containing the text to embed
            batch_size: Batch size for encoding

        Returns:
            Same chunks with 'embedding' field added
        """
        if not chunks:
            return chunks

        # Extract texts
        texts = [chunk[text_key] for chunk in chunks]

        # Get embeddings
        embeddings = self.embed_texts(texts, batch_size=batch_size)

        # Add embeddings to chunks
        for chunk, embedding in zip(chunks, embeddings):
            chunk["embedding"] = embedding

        return chunks

    def embed_query(self, query: str) -> List[float]:
        """
        Embed a search query.

        Note: For some models, query and document embeddings may need
        different processing. This method can be extended for such cases.

        Args:
            query: Search query text

        Returns:
            Embedding vector for the query
        """
        return self.embed_text(query)

    def similarity(self, embedding1: List[float], embedding2: List[float]) -> float:
        """
        Calculate cosine similarity between two embeddings.

        Args:
            embedding1: First embedding vector
            embedding2: Second embedding vector

        Returns:
            Cosine similarity score (0 to 1)
        """
        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)

        # Normalize
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return float(np.dot(vec1, vec2) / (norm1 * norm2))


# Singleton instance for convenience
_embedder_instance: Optional[Embedder] = None


def get_embedder(model_name: str = "all-MiniLM-L6-v2") -> Embedder:
    """
    Get or create a singleton embedder instance.

    Args:
        model_name: Model name (only used on first call)

    Returns:
        Embedder instance
    """
    global _embedder_instance

    if _embedder_instance is None:
        _embedder_instance = Embedder(model_name)

    return _embedder_instance


if __name__ == "__main__":
    # Test the embedder
    embedder = Embedder()

    # Test single text
    text = "This is a test sentence for embedding."
    embedding = embedder.embed_text(text)
    print(f"\nSingle text embedding:")
    print(f"  Text: {text}")
    print(f"  Embedding shape: {len(embedding)} dimensions")
    print(f"  First 5 values: {embedding[:5]}")

    # Test multiple texts
    texts = [
        "The quick brown fox jumps over the lazy dog.",
        "A fast auburn fox leaps above a sleepy canine.",
        "The weather is nice today.",
    ]
    embeddings = embedder.embed_texts(texts)

    print(f"\nMultiple text embeddings:")
    for i, (text, emb) in enumerate(zip(texts, embeddings)):
        print(f"  [{i}] {text[:50]}...")

    # Test similarity
    print(f"\nSimilarity scores:")
    print(f"  Text 0 vs Text 1: {embedder.similarity(embeddings[0], embeddings[1]):.4f}")
    print(f"  Text 0 vs Text 2: {embedder.similarity(embeddings[0], embeddings[2]):.4f}")
    print(f"  Text 1 vs Text 2: {embedder.similarity(embeddings[1], embeddings[2]):.4f}")

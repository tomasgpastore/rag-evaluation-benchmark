"""
Embedding Configuration Module for Presentation.
Adapted from backend/files/embedder.py
"""

from typing import List, Any
import chromadb
from chromadb.api.types import Documents, Embeddings
import os

# Hardcoded configuration for standalone script
LOCAL_MODEL = "all-MiniLM-L6-v2"
LOCAL_DIMENSIONS = 384

class LocalEmbeddingFunction(chromadb.EmbeddingFunction):
    """
    Local sentence-transformer embeddings.
    """

    def __init__(self, model_name: str = LOCAL_MODEL) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ImportError(
                "sentence-transformers not installed. "
                "Install with: pip install sentence-transformers"
            ) from exc
        
        print(f"[Embedder] Loading model: {model_name}...")
        self.model = SentenceTransformer(model_name)
        print(f"[Embedder] Model loaded.")

    def __call__(self, input: Documents) -> Embeddings:
        if not input:
            return []

        if isinstance(input, str):
            texts = [input]
        else:
            texts = list(input)

        # Generate embeddings
        embeddings = self.model.encode(texts, convert_to_numpy=True).tolist()
        return embeddings

def get_embedding_function() -> chromadb.EmbeddingFunction:
    """
    Return the embedding function for document indexing.
    """
    return LocalEmbeddingFunction(LOCAL_MODEL)

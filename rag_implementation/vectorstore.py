"""
Vector store module using ChromaDB.
Handles storage and retrieval of document embeddings.
"""

import os
from pathlib import Path
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings


class VectorStore:
    """
    Vector store using ChromaDB for persistent storage.
    """

    def __init__(
        self,
        persist_directory: str = "./chroma_db",
        collection_name: str = "documents"
    ):
        """
        Initialize the vector store with ChromaDB.

        Args:
            persist_directory: Directory to persist the database
            collection_name: Name of the collection to use
        """
        self.persist_directory = Path(persist_directory).resolve()
        self.collection_name = collection_name

        # Ensure directory exists
        self.persist_directory.mkdir(parents=True, exist_ok=True)

        print(f"Initializing ChromaDB...")
        print(f"  Persist directory: {self.persist_directory}")
        print(f"  Collection: {collection_name}")

        # Initialize ChromaDB client with persistence
        self.client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}  # Use cosine similarity
        )

        print(f"  Existing documents: {self.collection.count()}")

    def add_chunks(
        self,
        chunks: List[Dict[str, Any]],
        embeddings: Optional[List[List[float]]] = None
    ) -> int:
        """
        Add chunks to the vector store.

        Args:
            chunks: List of chunk dictionaries with 'id', 'text', and optionally 'embedding'
            embeddings: Optional list of embeddings (if not included in chunks)

        Returns:
            Number of chunks added
        """
        if not chunks:
            return 0

        # Extract data
        ids = [chunk["id"] for chunk in chunks]
        documents = [chunk["text"] for chunk in chunks]

        # Get embeddings
        if embeddings is not None:
            chunk_embeddings = embeddings
        else:
            chunk_embeddings = [chunk.get("embedding") for chunk in chunks]

        # Build metadata (exclude large fields)
        metadatas = []
        exclude_keys = {"id", "text", "embedding"}
        for chunk in chunks:
            metadata = {}
            for key, value in chunk.items():
                if key not in exclude_keys:
                    # ChromaDB only supports certain types
                    if isinstance(value, (str, int, float, bool)):
                        metadata[key] = value
                    elif isinstance(value, list) and all(isinstance(x, (str, int, float)) for x in value):
                        # Convert lists to JSON string
                        metadata[key] = str(value)
            metadatas.append(metadata)

        # Add to collection
        print(f"Adding {len(chunks)} chunks to vector store...")

        self.collection.add(
            ids=ids,
            embeddings=chunk_embeddings,
            documents=documents,
            metadatas=metadatas
        )

        print(f"  Total documents in collection: {self.collection.count()}")

        return len(chunks)

    def search(
        self,
        query_embedding: List[float],
        k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar chunks.

        Args:
            query_embedding: Query embedding vector
            k: Number of results to return
            filter_metadata: Optional metadata filter

        Returns:
            List of results with 'id', 'text', 'metadata', and 'similarity'
        """
        # Query the collection
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=k,
            where=filter_metadata,
            include=["documents", "metadatas", "distances"]
        )

        # Format results
        formatted_results = []

        if results and results["ids"] and len(results["ids"]) > 0:
            ids = results["ids"][0]
            documents = results["documents"][0] if results["documents"] else []
            metadatas = results["metadatas"][0] if results["metadatas"] else []
            distances = results["distances"][0] if results["distances"] else []

            for i, doc_id in enumerate(ids):
                # Convert distance to similarity (ChromaDB returns distances)
                # For cosine distance: similarity = 1 - distance
                distance = distances[i] if i < len(distances) else 0
                similarity = 1 - distance

                result = {
                    "id": doc_id,
                    "text": documents[i] if i < len(documents) else "",
                    "metadata": metadatas[i] if i < len(metadatas) else {},
                    "similarity": similarity,
                    "distance": distance
                }
                formatted_results.append(result)

        return formatted_results

    def delete_by_file_id(self, file_id: str) -> int:
        """
        Delete all chunks associated with a file.

        Args:
            file_id: The file ID to delete

        Returns:
            Number of chunks deleted
        """
        # Get all chunks with this file_id
        results = self.collection.get(
            where={"file_id": file_id},
            include=["metadatas"]
        )

        if not results["ids"]:
            return 0

        count = len(results["ids"])
        self.collection.delete(ids=results["ids"])

        print(f"Deleted {count} chunks for file_id: {file_id}")
        return count

    def get_all_file_ids(self) -> List[str]:
        """
        Get all unique file IDs in the collection.

        Returns:
            List of unique file IDs
        """
        results = self.collection.get(include=["metadatas"])

        file_ids = set()
        for metadata in results.get("metadatas", []):
            if metadata and "file_id" in metadata:
                file_ids.add(metadata["file_id"])

        return list(file_ids)

    def count(self) -> int:
        """Get total number of documents in the collection."""
        return self.collection.count()

    def clear(self) -> None:
        """Clear all documents from the collection."""
        self.client.delete_collection(self.collection_name)
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        print("Collection cleared")

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the vector store."""
        return {
            "collection_name": self.collection_name,
            "persist_directory": str(self.persist_directory),
            "total_documents": self.collection.count(),
            "unique_files": len(self.get_all_file_ids())
        }


# Singleton instance
_vectorstore_instance: Optional[VectorStore] = None


def get_vectorstore(
    persist_directory: str = "./chroma_db",
    collection_name: str = "documents"
) -> VectorStore:
    """
    Get or create a singleton vector store instance.

    Args:
        persist_directory: Directory to persist the database
        collection_name: Name of the collection

    Returns:
        VectorStore instance
    """
    global _vectorstore_instance

    if _vectorstore_instance is None:
        _vectorstore_instance = VectorStore(persist_directory, collection_name)

    return _vectorstore_instance


if __name__ == "__main__":
    # Test the vector store
    import numpy as np

    print("Testing VectorStore...")

    # Initialize
    store = VectorStore(persist_directory="./test_chroma_db")

    # Create test chunks with embeddings
    embedding_dim = 384  # all-MiniLM-L6-v2 dimension
    test_chunks = [
        {
            "id": "test:doc1:0",
            "text": "The quick brown fox jumps over the lazy dog.",
            "embedding": np.random.randn(embedding_dim).tolist(),
            "file_id": "doc1",
            "file_name": "test.txt",
            "chunk_index": 0
        },
        {
            "id": "test:doc1:1",
            "text": "A fast auburn fox leaps above a sleepy canine.",
            "embedding": np.random.randn(embedding_dim).tolist(),
            "file_id": "doc1",
            "file_name": "test.txt",
            "chunk_index": 1
        },
        {
            "id": "test:doc2:0",
            "text": "The weather is nice today.",
            "embedding": np.random.randn(embedding_dim).tolist(),
            "file_id": "doc2",
            "file_name": "weather.txt",
            "chunk_index": 0
        }
    ]

    # Add chunks
    store.add_chunks(test_chunks)

    # Search
    query_embedding = np.random.randn(embedding_dim).tolist()
    results = store.search(query_embedding, k=2)

    print("\nSearch results:")
    for r in results:
        print(f"  [{r['similarity']:.4f}] {r['text'][:50]}...")

    # Get stats
    print(f"\nStats: {store.get_stats()}")

    # Cleanup test db
    import shutil
    shutil.rmtree("./test_chroma_db", ignore_errors=True)
    print("\nTest database cleaned up.")

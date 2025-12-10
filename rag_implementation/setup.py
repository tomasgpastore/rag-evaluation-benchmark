#!/usr/bin/env python3
"""
Setup script to initialize the RAG system.
Downloads the embedding model and initializes ChromaDB.
Run this once before first use.
"""

import sys


def main():
    print("=" * 60)
    print("       RAG System Setup")
    print("=" * 60)
    print()

    # Step 1: Download embedding model
    print("[1/3] Downloading embedding model (all-MiniLM-L6-v2)...")
    print("      This may take a minute on first run (~90MB)...")
    print()

    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("all-MiniLM-L6-v2")

        # Quick test
        test_embedding = model.encode("test")
        print(f"      Model loaded successfully!")
        print(f"      Embedding dimension: {len(test_embedding)}")
        print()
    except Exception as e:
        print(f"      ERROR: Failed to load model: {e}")
        print("      Make sure sentence-transformers is installed:")
        print("      pip install sentence-transformers")
        sys.exit(1)

    # Step 2: Initialize ChromaDB
    print("[2/3] Initializing ChromaDB...")

    try:
        import chromadb
        from chromadb.config import Settings
        from pathlib import Path

        db_path = Path("./chroma_db")
        db_path.mkdir(parents=True, exist_ok=True)

        client = chromadb.PersistentClient(
            path=str(db_path),
            settings=Settings(anonymized_telemetry=False)
        )

        # Create default collection
        collection = client.get_or_create_collection(
            name="documents",
            metadata={"hnsw:space": "cosine"}
        )

        print(f"      ChromaDB initialized at: {db_path.resolve()}")
        print(f"      Collection 'documents' ready")
        print()
    except Exception as e:
        print(f"      ERROR: Failed to initialize ChromaDB: {e}")
        print("      Make sure chromadb is installed:")
        print("      pip install chromadb")
        sys.exit(1)

    # Step 3: Verify imports
    print("[3/3] Verifying all dependencies...")

    errors = []

    dependencies = [
        ("pymupdf4llm", "PDF parsing"),
        ("pptx", "PowerPoint parsing"),
        ("pandas", "Excel/CSV parsing"),
        ("openpyxl", "Excel files"),
        ("yaml", "YAML parsing"),
        ("tree_sitter_languages", "Code parsing"),
        ("odf", "OpenDocument formats"),
        ("striprtf", "RTF parsing"),
        ("langchain_text_splitters", "Text chunking"),
    ]

    for module, description in dependencies:
        try:
            __import__(module)
            print(f"      {description}: OK")
        except ImportError:
            errors.append((module, description))
            print(f"      {description}: MISSING")

    print()

    if errors:
        print("=" * 60)
        print("WARNING: Some dependencies are missing:")
        for module, desc in errors:
            print(f"  - {module} ({desc})")
        print()
        print("Install all dependencies with:")
        print("  pip install -r requirements.txt")
        print("=" * 60)
    else:
        print("=" * 60)
        print("Setup complete! All dependencies installed.")
        print()
        print("Run the search CLI with:")
        print("  python3 search.py")
        print("=" * 60)


if __name__ == "__main__":
    main()

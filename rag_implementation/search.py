#!/usr/bin/env python3
"""
Interactive RAG Search CLI.
Allows users to upload files and search through them using semantic search.
"""

import os
import sys
from pathlib import Path
from typing import Optional

from main import process_file, get_supported_extensions, is_supported
from embedder import Embedder
from vectorstore import VectorStore


def clear_screen():
    """Clear the terminal screen."""
    os.system('cls' if os.name == 'nt' else 'clear')


def print_header():
    """Print the application header."""
    print("=" * 60)
    print("           RAG Search - Semantic Document Search")
    print("=" * 60)
    print()


def print_supported_formats():
    """Print supported file formats."""
    extensions = sorted(get_supported_extensions())
    print("Supported file formats:")
    print("  " + ", ".join(extensions))
    print()


def get_file_path() -> Optional[str]:
    """Get file path from user."""
    file_path = input("\nEnter file path (or 'cancel'): ").strip()

    # Remove quotes if present
    file_path = file_path.strip('"').strip("'")

    if not file_path or file_path.lower() == 'cancel':
        return None

    # Expand user path
    file_path = os.path.expanduser(file_path)

    if not os.path.exists(file_path):
        print(f"Error: File not found: {file_path}")
        return None

    if not is_supported(file_path):
        print(f"Error: Unsupported file type: {Path(file_path).suffix}")
        print_supported_formats()
        return None

    return file_path


def upload_and_index_file(embedder: Embedder, vectorstore: VectorStore) -> bool:
    """Handle file upload and indexing."""
    file_path = get_file_path()

    if not file_path:
        print("No file selected.")
        return False

    try:
        # Process the file (parse and chunk)
        print(f"\nProcessing file: {file_path}")
        chunks = process_file(file_path)

        if not chunks:
            print("No chunks generated from file.")
            return False

        # Embed the chunks
        print(f"\nGenerating embeddings for {len(chunks)} chunks...")
        chunks = embedder.embed_chunks(chunks)

        # Add to vector store
        print(f"\nAdding chunks to vector store...")
        vectorstore.add_chunks(chunks)

        print(f"\n{'='*60}")
        print(f"Successfully indexed {len(chunks)} chunks from {Path(file_path).name}")
        print(f"Total documents in database: {vectorstore.count()}")
        print(f"{'='*60}")

        return True

    except Exception as e:
        print(f"\nError processing file: {e}")
        import traceback
        traceback.print_exc()
        return False


def search_documents(
    embedder: Embedder,
    vectorstore: VectorStore,
    query: str,
    k: int
) -> None:
    """Search documents and display results."""
    # Embed the query
    print(f"\nSearching for: \"{query}\"")
    print(f"Returning top {k} results...")

    query_embedding = embedder.embed_query(query)

    # Search
    results = vectorstore.search(query_embedding, k=k)

    if not results:
        print("\nNo results found.")
        return

    # Display results
    print(f"\n{'='*60}")
    print(f"Found {len(results)} results:")
    print(f"{'='*60}\n")

    for i, result in enumerate(results, 1):
        similarity = result["similarity"]
        text = result["text"]
        metadata = result["metadata"]

        # Get metadata info
        file_name = metadata.get("file_name", "Unknown")
        page_start = metadata.get("page_start", "?")
        page_end = metadata.get("page_end", "?")
        chunk_index = metadata.get("chunk_index", "?")

        # Format similarity as percentage
        sim_pct = similarity * 100

        print(f"[{i}] Similarity: {sim_pct:.1f}%")
        print(f"    File: {file_name}")
        if page_start != "?" and page_start == page_end:
            print(f"    Page: {page_start}")
        elif page_start != "?":
            print(f"    Pages: {page_start}-{page_end}")
        print(f"    Chunk: #{chunk_index}")
        print(f"    {'-'*50}")

        # Truncate long text for display
        display_text = text
        if len(display_text) > 500:
            display_text = display_text[:500] + "..."

        # Indent the text
        for line in display_text.split('\n'):
            print(f"    {line}")

        print()


def get_k_value() -> int:
    """Get the k value from user."""
    while True:
        try:
            k_input = input("\nHow many results would you like? (default: 5): ").strip()
            if not k_input:
                return 5
            k = int(k_input)
            if k < 1:
                print("Please enter a positive number.")
                continue
            if k > 50:
                print("Maximum is 50 results.")
                return 50
            return k
        except ValueError:
            print("Please enter a valid number.")


def main():
    """Main entry point."""
    clear_screen()
    print_header()

    # Initialize components
    print("Initializing components...\n")

    try:
        embedder = Embedder()
        vectorstore = VectorStore()
    except Exception as e:
        print(f"Error initializing: {e}")
        sys.exit(1)

    print(f"\nVector store contains {vectorstore.count()} documents.")

    # Main interaction loop
    while True:
        print("\n" + "=" * 60)
        print("Options:")
        print("  1. Upload and index a file")
        print("  2. Search documents")
        print("  3. View database stats")
        print("  4. Clear database")
        print("  5. Exit")
        print("=" * 60)

        choice = input("\nEnter choice (1-5): ").strip()

        if choice == "1":
            # Upload file
            print("\n--- Upload File ---")
            print_supported_formats()

            confirm = input("Would you like to upload a file? (y/n): ").strip().lower()
            if confirm in ['y', 'yes']:
                upload_and_index_file(embedder, vectorstore)
            else:
                print("Upload cancelled.")

        elif choice == "2":
            # Search
            if vectorstore.count() == 0:
                print("\nNo documents in database. Please upload a file first.")
                continue

            print("\n--- Search Documents ---")
            print(f"Database contains {vectorstore.count()} document chunks.")

            # Get k value
            k = get_k_value()

            # Search loop
            while True:
                query = input("\nEnter search query (or 'back' to return): ").strip()

                if not query:
                    continue

                if query.lower() == 'back':
                    break

                search_documents(embedder, vectorstore, query, k)

                # Option to change k
                change_k = input("\nChange number of results? (y/n): ").strip().lower()
                if change_k in ['y', 'yes']:
                    k = get_k_value()

        elif choice == "3":
            # View stats
            print("\n--- Database Statistics ---")
            stats = vectorstore.get_stats()
            for key, value in stats.items():
                print(f"  {key}: {value}")

            file_ids = vectorstore.get_all_file_ids()
            if file_ids:
                print(f"\nIndexed files ({len(file_ids)}):")
                for file_id in file_ids[:10]:  # Show first 10
                    print(f"  - {file_id}")
                if len(file_ids) > 10:
                    print(f"  ... and {len(file_ids) - 10} more")

        elif choice == "4":
            # Clear database
            print("\n--- Clear Database ---")
            confirm = input("Are you sure you want to clear all documents? (yes/no): ").strip().lower()
            if confirm == 'yes':
                vectorstore.clear()
                print("Database cleared.")
            else:
                print("Cancelled.")

        elif choice == "5":
            # Exit
            print("\nGoodbye!")
            break

        else:
            print("Invalid choice. Please enter 1-5.")


if __name__ == "__main__":
    main()

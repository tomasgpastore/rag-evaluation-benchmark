import os
import sys
import argparse
import time
import uuid
import chromadb
from pathlib import Path

# Add current directory to path to allow imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from parser import PDFParser
from chunker import Chunker
from embedder import get_embedding_function

def index_directory(directory_path: str, chroma_path: str = "./chroma_db"):
    """
    Index all PDFs in the given directory.
    """
    directory = Path(directory_path).resolve()
    if not directory.exists():
        print(f"Error: Directory not found: {directory}")
        return

    print(f"Indexing PDFs in: {directory}")
    print(f"Storage path: {chroma_path}")

    # Initialize components
    parser = PDFParser()
    chunker = Chunker()
    
    try:
        embedding_fn = get_embedding_function()
    except Exception as e:
        print(f"Failed to initialize embedder: {e}")
        return

    # Initialize ChromaDB
    client = chromadb.PersistentClient(path=chroma_path)
    collection = client.get_or_create_collection(
        name="pdf_documents",
        embedding_function=embedding_fn
    )

    # Scan for PDFs
    pdf_files = list(directory.glob("**/*.pdf"))
    print(f"Found {len(pdf_files)} PDF files.")

    for pdf_file in pdf_files:
        print(f"\nProcessing: {pdf_file.name}")
        
        # 1. Parse
        parsed_data = parser.parse(str(pdf_file))
        if not parsed_data:
            continue
            
        text_content = parsed_data['content']['raw_text']
        metadata = parsed_data['metadata']
        
        # 2. Chunk
        chunks = chunker.chunk(text_content, metadata)
        print(f"  Generated {len(chunks)} chunks.")
        
        if not chunks:
            continue

        # 3. Add to ChromaDB
        ids = [str(uuid.uuid4()) for _ in chunks]
        documents = [chunk['text'] for chunk in chunks]
        metadatas = []
        
        for i, chunk in enumerate(chunks):
            meta = chunk['metadata'].copy()
            meta['source'] = str(pdf_file)
            meta['chunk_index'] = i
            metadatas.append(meta)

        try:
            collection.add(
                ids=ids,
                documents=documents,
                metadatas=metadatas
            )
            print(f"  Successfully indexed {len(chunks)} chunks.")
        except Exception as e:
            print(f"  Error indexing chunks: {e}")

    print("\nIndexing complete!")
    print(f"Total documents in collection: {collection.count()}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Index PDFs in a directory.")
    parser.add_argument("directory", help="Path to the directory containing PDFs")
    args = parser.parse_args()
    
    index_directory(args.directory)

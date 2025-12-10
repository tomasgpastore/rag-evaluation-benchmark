import argparse
import sys
import os
import chromadb

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from embedder import get_embedding_function

def query_index(query_text: str, n_results: int = 3, chroma_path: str = "./chroma_db"):
    """
    Search the ChromaDB index for the most relevant chunks.
    """
    print(f"Querying: '{query_text}'")
    
    try:
        embedding_fn = get_embedding_function()
    except Exception as e:
        print(f"Failed to initialize embedder: {e}")
        return

    client = chromadb.PersistentClient(path=chroma_path)
    
    try:
        collection = client.get_collection(
            name="pdf_documents",
            embedding_function=embedding_fn
        )
    except Exception:
        print("Error: Collection 'pdf_documents' not found. Did you run index.py?")
        return

    results = collection.query(
        query_texts=[query_text],
        n_results=n_results
    )

    print(f"\nFound {len(results['ids'][0])} results:\n")
    
    for i in range(len(results['ids'][0])):
        doc_id = results['ids'][0][i]
        doc_text = results['documents'][0][i]
        metadata = results['metadatas'][0][i]
        distance = results['distances'][0][i]
        
        print(f"--- Result {i+1} (Distance: {distance:.4f}) ---")
        print(f"Source: {metadata.get('source', 'Unknown')}")
        print(f"Content: {doc_text[:200]}...") # Preview first 200 chars
        print("-" * 40)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Query the PDF index.")
    parser.add_argument("query", help="The search query")
    parser.add_argument("--top-k", type=int, default=3, help="Number of results to return")
    args = parser.parse_args()
    
    query_index(args.query, args.top_k)

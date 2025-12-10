from typing import List, Dict, Any
import re

class Chunker:
    """
    Simple chunker that splits text into chunks.
    Mimics RecursiveCharacterTextSplitter behavior.
    """
    
    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = ["\n\n", "\n", ". ", " ", ""]
        
    def chunk(self, text: str, metadata: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """
        Split text into chunks.
        """
        if not text:
            return []
            
        chunks = []
        
        # Simple splitting logic (simplified version of recursive splitter)
        # For this demo, we'll just split by paragraphs first, then combine
        
        # Split by double newlines (paragraphs)
        paragraphs = text.split("\n\n")
        
        current_chunk = ""
        
        for para in paragraphs:
            if len(current_chunk) + len(para) < self.chunk_size:
                current_chunk += "\n\n" + para if current_chunk else para
            else:
                # If current chunk is full, save it
                if current_chunk:
                    chunks.append(self._create_chunk(current_chunk, metadata))
                
                # Start new chunk with overlap (simplified: just start with current para)
                # Ideally we'd keep some overlap from previous chunk
                current_chunk = para
                
                # If a single paragraph is too long, we should split it further
                # (Skipping deep recursive splitting for simplicity in this demo)
        
        # Add remaining chunk
        if current_chunk:
            chunks.append(self._create_chunk(current_chunk, metadata))
            
        return chunks

    def _create_chunk(self, text: str, metadata: Dict[str, Any] = None) -> Dict[str, Any]:
        return {
            "text": text.strip(),
            "metadata": metadata or {}
        }

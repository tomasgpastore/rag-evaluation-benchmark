"""
Standard schema for parser outputs.
All parsers (PDF, PPTX, Excel, Code, etc.) should return data in this format.
"""

from typing import TypedDict, Optional, List, Dict, Any, Literal
from datetime import datetime


class FileMetadata(TypedDict, total=False):
    """Metadata about the source file."""
    size_bytes: int
    page_count: Optional[int]  # For documents with pages (PDF, PPTX)
    created_at: Optional[str]  # ISO 8601 format
    modified_at: Optional[str]  # ISO 8601 format
    author: Optional[str]
    # Additional fields can be added per file type


class FileContent(TypedDict, total=False):
    """Extracted content from the file."""
    raw_text: str  # Full extracted text (in Markdown for textual content)
    structured_data: Optional[Any]  # For tables, code AST, or dicts
    images: List[Any]  # Optional: extracted images or diagrams
    captions: List[str]  # Optional: auto-captions if available
    # For PDFs specifically
    page_markers: Optional[Dict[int, int]]  # Character positions mapped to page numbers


class ParsingSummary(TypedDict, total=False):
    """Summary statistics about the parsing process."""
    num_chars: int
    num_tokens_est: int  # Estimated token count
    num_pages: Optional[int]  # For paginated documents
    parser: str  # Parser name and version
    parsing_time_sec: float


class ParsedDocument(TypedDict):
    """
    Standard schema for all parser outputs.

    This unified format allows:
    - Local indexers to work with file paths
    - Cloud connectors (S3, Google Drive) to work with streams
    - Consistent processing pipeline regardless of source
    """
    file_id: str  # unique internal ID (UUID4)
    file_name: str  # name of the file
    file_path: Optional[str]  # local absolute path (if available, None for streams)
    modality: Literal["text", "code", "image", "audio", "video"]
    source: str  # "local" | "google_drive" | "confluence" | "s3" | etc.
    mime_type: str  # actual MIME type
    metadata: FileMetadata
    content: FileContent
    parsing_summary: ParsingSummary

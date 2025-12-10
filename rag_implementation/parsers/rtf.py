"""
RTF to Markdown parser module.
Converts Rich Text Format files to Markdown format.
"""

import time
from io import BytesIO
from pathlib import Path
from typing import Union
from datetime import datetime
import uuid

from striprtf.striprtf import rtf_to_text

from parsers.schemas import ParsedDocument


# MIME type mapping
MIME_TYPES = {
    '.rtf': 'text/rtf',
}


def convert_rtf_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local"
) -> ParsedDocument:
    """
    Converts RTF (Rich Text Format) to Markdown.
    Supports both local file paths and BytesIO streams.

    Note: RTF formatting is lost during conversion - only plain text is extracted.
    This is acceptable for RAG use cases where semantic content matters more than formatting.

    Args:
        source: Either a file path (str or Path) or BytesIO stream
        file_name: Optional file name
        source_type: Source of the file ("local", "google_drive", "s3", etc.)

    Returns:
        ParsedDocument: Standardized document schema
    """
    start_time = time.time()
    print(f"Starting RTF to Markdown conversion...")

    # File metadata initialization
    file_path = None
    file_size = None
    file_created = None
    file_modified = None

    # Handle source type
    if isinstance(source, BytesIO):
        source.seek(0)
        rtf_bytes = source.read()
        file_size = len(rtf_bytes)
        file_name = file_name or "document.rtf"

        # Decode RTF bytes to string
        try:
            rtf_content = rtf_bytes.decode('utf-8', errors='replace')
        except Exception as e:
            print(f"Warning: Failed to decode RTF with UTF-8, trying latin-1: {e}")
            rtf_content = rtf_bytes.decode('latin-1', errors='replace')

    elif isinstance(source, (str, Path)):
        source_path = Path(source)
        file_path = str(source_path.absolute())
        file_name = file_name or source_path.name

        # Get file stats
        stat = source_path.stat()
        file_size = stat.st_size
        file_created = datetime.fromtimestamp(stat.st_ctime).isoformat() + "Z"
        file_modified = datetime.fromtimestamp(stat.st_mtime).isoformat() + "Z"

        # Read RTF content
        try:
            with open(source_path, 'r', encoding='utf-8', errors='replace') as f:
                rtf_content = f.read()
        except Exception as e:
            print(f"Warning: Failed to read RTF with UTF-8, trying latin-1: {e}")
            with open(source_path, 'r', encoding='latin-1', errors='replace') as f:
                rtf_content = f.read()
    else:
        raise TypeError(f"source must be str, Path, or BytesIO, got {type(source)}")

    # Convert RTF to plain text using striprtf
    try:
        plain_text = rtf_to_text(rtf_content)
    except Exception as e:
        print(f"Error converting RTF to text: {e}")
        # Fallback: return raw RTF if conversion fails
        plain_text = rtf_content

    # Format as markdown with document title
    markdown_content = f"# {file_name}\n\n{plain_text.strip()}"

    # Calculate statistics
    total_time = time.time() - start_time
    num_chars = len(markdown_content)
    num_tokens_est = num_chars // 4

    # Build ParsedDocument
    parsed_document: ParsedDocument = {
        "file_id": str(uuid.uuid4()),
        "file_name": file_name,
        "file_path": file_path,
        "modality": "text",
        "source": source_type,
        "mime_type": MIME_TYPES['.rtf'],
        "metadata": {
            "size_bytes": file_size,
            "created_at": file_created,
            "modified_at": file_modified,
        },
        "content": {
            "raw_text": markdown_content,
            "structured_data": None,
            "images": [],
            "captions": [],
        },
        "parsing_summary": {
            "num_chars": num_chars,
            "num_tokens_est": num_tokens_est,
            "parser": "rtf_parser_v1.0",
            "parsing_time_sec": total_time,
        },
    }

    # Print summary
    print(f"RTF conversion completed in {total_time:.3f}s")
    print(f"Generated {num_chars:,} characters ({num_tokens_est:,} estimated tokens)")

    return parsed_document

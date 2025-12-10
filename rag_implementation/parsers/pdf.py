"""
PDF to Markdown parser module.
Converts PDF files to Markdown format with page tracking metadata.
"""

import time
import pymupdf4llm
from io import BytesIO
from pathlib import Path
from typing import Union
from datetime import datetime
import uuid
import os
import fitz  # PyMuPDF

from parsers.schemas import ParsedDocument


def convert_pdf_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local"
) -> ParsedDocument:
    """
    Converts PDF to Markdown using PyMuPDF4LLM.
    Supports both local file paths and BytesIO streams.
    Returns a standardized ParsedDocument schema.

    Args:
        source: Either a file path (str or Path) or BytesIO stream containing PDF data
        file_name: Optional file name (extracted from path if not provided)
        source_type: Source of the file ("local", "google_drive", "s3", etc.)

    Returns:
        ParsedDocument: Standardized document schema with extracted content and metadata

    Examples:
        # From local file path
        doc = convert_pdf_to_markdown("/path/to/file.pdf")

        # From BytesIO stream (e.g., from S3 or Google Drive)
        with open("file.pdf", "rb") as f:
            stream = BytesIO(f.read())
        doc = convert_pdf_to_markdown(stream, file_name="report.pdf", source_type="s3")
    """
    start_time = time.time()
    print(f"Starting PDF to Markdown conversion with PyMuPDF4LLM...")

    # Determine file path and name based on source type
    file_path = None
    file_size = None
    file_created = None
    file_modified = None

    if isinstance(source, BytesIO):
        # Reset stream position
        source.seek(0)
        # Create PyMuPDF Document from stream
        doc = fitz.open(stream=source, filetype="pdf")
        # Get size from stream
        source.seek(0, 2)  # Seek to end
        file_size = source.tell()
        source.seek(0)  # Reset to beginning

        # Use provided file_name or default
        if file_name is None:
            file_name = "document.pdf"

    elif isinstance(source, (str, Path)):
        # Open from file path
        source_path = Path(source)
        doc = fitz.open(str(source_path))

        # Extract file metadata from filesystem
        file_path = str(source_path.absolute())
        file_name = file_name or source_path.name

        # Get file stats
        stat = source_path.stat()
        file_size = stat.st_size
        file_created = datetime.fromtimestamp(stat.st_ctime).isoformat() + "Z"
        file_modified = datetime.fromtimestamp(stat.st_mtime).isoformat() + "Z"
    else:
        raise TypeError(f"source must be str, Path, or BytesIO, got {type(source)}")

    # Convert PDF to markdown using the document object
    markdown_result = pymupdf4llm.to_markdown(doc, page_chunks=True, write_images=False)

    # Handle both list and string outputs
    page_markers = {}
    if isinstance(markdown_result, list):
        # When page_chunks=True, it returns a list of dicts with page content
        markdown_parts = []
        char_pos = 0
        for i, page_data in enumerate(markdown_result):
            if isinstance(page_data, dict):
                content = page_data.get('text', '')
            else:
                content = str(page_data)

            page_markers[char_pos] = i + 1
            markdown_parts.append(content)
            char_pos += len(content) + 1  # +1 for newline

        markdown_content = '\n'.join(markdown_parts)
    else:
        # Fallback for string output
        markdown_content = markdown_result
        lines = markdown_content.split('\n')
        current_page = 1
        char_pos = 0

        for i, line in enumerate(lines):
            if line.strip() == "-----" and i > 0:
                page_markers[char_pos] = current_page
                current_page += 1
            char_pos += len(line) + 1

    # Extract PDF metadata
    pdf_metadata = doc.metadata
    author = pdf_metadata.get("author") or pdf_metadata.get("creator") or None

    page_count = doc.page_count
    doc.close()

    total_time = time.time() - start_time

    # Count headers at each level
    header_counts = {}
    for level in range(1, 7):
        pattern = '\n' + '#' * level + ' '
        count = markdown_content.count(pattern)
        if count > 0:
            header_counts[f"Level {level} ('{pattern.strip()}')"] = count

    # Estimate token count (rough approximation: 1 token ≈ 4 characters)
    num_tokens_est = len(markdown_content) // 4

    # Build the standardized schema
    parsed_document: ParsedDocument = {
        "file_id": str(uuid.uuid4()),
        "file_name": file_name,
        "file_path": file_path,
        "modality": "text",
        "source": source_type,
        "mime_type": "application/pdf",
        "metadata": {
            "size_bytes": file_size,
            "page_count": page_count,
            "created_at": file_created,
            "modified_at": file_modified,
            "author": author,
        },
        "content": {
            "raw_text": markdown_content,
            "structured_data": None,
            "images": [],
            "captions": [],
            "page_markers": page_markers,
        },
        "parsing_summary": {
            "num_chars": len(markdown_content),
            "num_tokens_est": num_tokens_est,
            "num_pages": page_count,
            "parser": "pdf_parser_v1.0",
            "parsing_time_sec": total_time,
        },
    }

    # Print summary
    print(f"PDF to Markdown conversion completed in {total_time:.3f}s")
    print(f"Generated {len(markdown_content):,} characters ({num_tokens_est:,} estimated tokens)")
    print(f"Document has {page_count} pages")
    print(f"Headers found: {header_counts}")
    print(f"Total headers: {sum(header_counts.values())}")

    return parsed_document

"""
ODP (OpenDocument Presentation) to Markdown parser module.
Converts LibreOffice Impress and other OpenDocument Presentation files to Markdown format.
"""

import time
from io import BytesIO
from pathlib import Path
from typing import Union, Dict, List
from datetime import datetime
import uuid

from odf import text, teletype
from odf.opendocument import load
from odf.draw import Page, Frame
from odf.table import Table, TableRow, TableCell

from parsers.schemas import ParsedDocument


# MIME type mapping
MIME_TYPES = {
    '.odp': 'application/vnd.oasis.opendocument.presentation',
}


def extract_table_as_markdown(table: Table) -> str:
    """
    Extract ODF table and format as Markdown table.

    Args:
        table: ODF Table object

    Returns:
        Markdown formatted table string
    """
    rows = table.getElementsByType(TableRow)
    if not rows:
        return ""

    markdown_lines = []

    for row_idx, row in enumerate(rows):
        cells = row.getElementsByType(TableCell)
        row_data = []

        for cell in cells:
            cell_text = teletype.extractText(cell).strip().replace('\n', ' ')
            row_data.append(cell_text)

        # Format as markdown table row
        markdown_lines.append("| " + " | ".join(row_data) + " |")

        # Add separator after header row (first row)
        if row_idx == 0:
            separator = "| " + " | ".join(["---"] * len(row_data)) + " |"
            markdown_lines.append(separator)

    return "\n".join(markdown_lines)


def convert_odp_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local"
) -> ParsedDocument:
    """
    Converts OpenDocument Presentation (ODP) to Markdown.
    Supports both local file paths and BytesIO streams.

    Args:
        source: Either a file path (str or Path) or BytesIO stream
        file_name: Optional file name
        source_type: Source of the file ("local", "google_drive", "s3", etc.)

    Returns:
        ParsedDocument: Standardized document schema
    """
    start_time = time.time()
    print(f"Starting ODP to Markdown conversion...")

    # File metadata initialization
    file_path = None
    file_size = None
    file_created = None
    file_modified = None

    # Handle source type
    if isinstance(source, BytesIO):
        source.seek(0, 2)
        file_size = source.tell()
        source.seek(0)
        file_name = file_name or "presentation.odp"

        # Load ODP from stream
        doc = load(source)

    elif isinstance(source, (str, Path)):
        source_path = Path(source)
        file_path = str(source_path.absolute())
        file_name = file_name or source_path.name

        # Get file stats
        stat = source_path.stat()
        file_size = stat.st_size
        file_created = datetime.fromtimestamp(stat.st_ctime).isoformat() + "Z"
        file_modified = datetime.fromtimestamp(stat.st_mtime).isoformat() + "Z"

        # Load ODP from path
        doc = load(str(source_path))

    else:
        raise TypeError(f"source must be str, Path, or BytesIO, got {type(source)}")

    # Extract document metadata
    try:
        meta = doc.meta
        author = None
        if hasattr(meta, 'getElementsByType'):
            from odf.meta import InitialCreator
            creators = meta.getElementsByType(InitialCreator)
            if creators:
                author = teletype.extractText(creators[0])
    except Exception as e:
        print(f"Warning: Could not extract metadata: {e}")
        author = None

    # Extract all slides (pages)
    pages = doc.getElementsByType(Page)
    total_slides = len(pages)
    print(f"Found {total_slides} slides")

    # Initialize extraction
    markdown_parts = []
    slide_markers = {}  # character position -> slide number
    slides_data = []
    all_tables = []
    char_position = 0

    # Iterate through slides
    for slide_num, page in enumerate(pages, start=1):
        # Mark slide start position
        slide_markers[char_position] = slide_num

        # Slide header
        slide_header = f"# Slide {slide_num}"
        markdown_parts.append(slide_header)
        char_position += len(slide_header) + 1

        # Initialize slide metadata
        slide_meta = {
            "slide_number": slide_num,
            "title": None,
            "has_table": False,
            "text_length": 0
        }

        # Extract frames (text boxes, shapes, etc.)
        frames = page.getElementsByType(Frame)
        slide_text_parts = []
        slide_title = None

        for frame in frames:
            # Extract text from frame
            text_boxes = frame.getElementsByType(text.P)
            frame_text_parts = []

            for para in text_boxes:
                para_text = teletype.extractText(para).strip()
                if para_text:
                    frame_text_parts.append(para_text)

            # Check if this frame contains a table
            tables = frame.getElementsByType(Table)
            for table in tables:
                slide_meta["has_table"] = True
                table_md = extract_table_as_markdown(table)
                if table_md:
                    markdown_parts.append(table_md)
                    char_position += len(table_md) + 1

                    # Store table data
                    rows = table.getElementsByType(TableRow)
                    table_data = []
                    for row in rows:
                        cells = row.getElementsByType(TableCell)
                        row_data = [teletype.extractText(cell).strip() for cell in cells]
                        table_data.append(row_data)

                    all_tables.append({
                        "slide_number": slide_num,
                        "rows": len(table_data),
                        "cols": len(table_data[0]) if table_data else 0,
                        "data": table_data
                    })

            # Combine frame text
            if frame_text_parts:
                frame_text = "\n".join(frame_text_parts)

                # First text frame might be the title
                if slide_title is None and frame_text:
                    slide_title = frame_text
                    slide_meta["title"] = slide_title
                    title_md = f"## {slide_title}"
                    markdown_parts.append(title_md)
                    char_position += len(title_md) + 1
                else:
                    slide_text_parts.append(frame_text)

        # Add body text
        if slide_text_parts:
            body_text = "\n\n".join(slide_text_parts)
            markdown_parts.append(body_text)
            char_position += len(body_text) + 1
            slide_meta["text_length"] += len(body_text)

        # Add blank line between slides
        markdown_parts.append("")
        char_position += 1

        slides_data.append(slide_meta)

    # Combine all markdown parts
    markdown_content = "\n".join(markdown_parts)

    # Calculate statistics
    total_time = time.time() - start_time
    num_chars = len(markdown_content)
    num_tokens_est = num_chars // 4

    # Build structured data
    structured_data = {
        "total_slides": total_slides,
        "slides": slides_data,
        "has_tables": len(all_tables) > 0,
        "tables": all_tables if all_tables else None
    }

    # Build ParsedDocument
    parsed_document: ParsedDocument = {
        "file_id": str(uuid.uuid4()),
        "file_name": file_name,
        "file_path": file_path,
        "modality": "text",
        "source": source_type,
        "mime_type": MIME_TYPES['.odp'],
        "metadata": {
            "size_bytes": file_size,
            "created_at": file_created,
            "modified_at": file_modified,
            "author": author,
            "slide_count": total_slides,
        },
        "content": {
            "raw_text": markdown_content,
            "structured_data": structured_data,
            "images": [],
            "captions": [],
            "slide_markers": slide_markers,  # Use slide_markers instead of page_markers
        },
        "parsing_summary": {
            "num_chars": num_chars,
            "num_tokens_est": num_tokens_est,
            "parser": "odp_parser_v1.0",
            "parsing_time_sec": total_time,
        },
    }

    # Print summary
    print(f"ODP conversion completed in {total_time:.3f}s")
    print(f"Generated {num_chars:,} characters ({num_tokens_est:,} estimated tokens)")
    print(f"Processed {total_slides} slides")
    if all_tables:
        print(f"Extracted {len(all_tables)} tables")

    return parsed_document

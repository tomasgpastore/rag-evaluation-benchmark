"""
PowerPoint (PPTX) to Markdown parser module.
Converts PowerPoint presentations to Markdown format with slide tracking metadata.
"""

import time
from io import BytesIO
from pathlib import Path
from typing import Union, Optional, Dict, List, Any
from datetime import datetime
import uuid

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from parsers.schemas import ParsedDocument


def extract_table_as_markdown(table) -> str:
    """
    Extract table data and format as markdown table.

    Args:
        table: python-pptx Table object

    Returns:
        Markdown formatted table string
    """
    if not table or table.rows is None or len(table.rows) == 0:
        return ""

    markdown_lines = []

    # Extract all rows
    for row_idx, row in enumerate(table.rows):
        row_data = []
        for cell in row.cells:
            cell_text = cell.text.strip().replace('\n', ' ')
            row_data.append(cell_text)

        # Format as markdown table row
        markdown_lines.append("| " + " | ".join(row_data) + " |")

        # Add separator after header row (first row)
        if row_idx == 0:
            separator = "| " + " | ".join(["---"] * len(row_data)) + " |"
            markdown_lines.append(separator)

    return "\n".join(markdown_lines)


def extract_table_as_data(table) -> List[List[str]]:
    """
    Extract table data as 2D array for structured_data.

    Args:
        table: python-pptx Table object

    Returns:
        2D list of cell values
    """
    if not table or table.rows is None:
        return []

    data = []
    for row in table.rows:
        row_data = []
        for cell in row.cells:
            row_data.append(cell.text.strip())
        data.append(row_data)

    return data


def convert_pptx_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local"
) -> ParsedDocument:
    """
    Converts PowerPoint presentations to Markdown using python-pptx.
    Supports both local file paths and BytesIO streams.
    Returns a standardized ParsedDocument schema.

    Args:
        source: Either a file path (str or Path) or BytesIO stream containing PPTX data
        file_name: Optional file name (extracted from path if not provided)
        source_type: Source of the file ("local", "google_drive", "s3", etc.)

    Returns:
        ParsedDocument: Standardized document schema with extracted content and metadata

    Examples:
        # From local file path
        doc = convert_pptx_to_markdown("/path/to/presentation.pptx")

        # From BytesIO stream (e.g., from S3 or Google Drive)
        with open("presentation.pptx", "rb") as f:
            stream = BytesIO(f.read())
        doc = convert_pptx_to_markdown(stream, file_name="presentation.pptx", source_type="s3")
    """
    start_time = time.time()
    print(f"Starting PPTX to Markdown conversion with python-pptx...")

    # Determine file path and metadata based on source type
    file_path = None
    file_size = None
    file_created = None
    file_modified = None

    if isinstance(source, BytesIO):
        # Get size from stream
        source.seek(0, 2)  # Seek to end
        file_size = source.tell()
        source.seek(0)  # Reset to beginning

        # Use provided file_name or default
        if file_name is None:
            file_name = "presentation.pptx"

        # Open presentation from stream
        prs = Presentation(source)

    elif isinstance(source, (str, Path)):
        # Open from file path
        source_path = Path(source)

        # Extract file metadata from filesystem
        file_path = str(source_path.absolute())
        file_name = file_name or source_path.name

        # Get file stats
        stat = source_path.stat()
        file_size = stat.st_size
        file_created = datetime.fromtimestamp(stat.st_ctime).isoformat() + "Z"
        file_modified = datetime.fromtimestamp(stat.st_mtime).isoformat() + "Z"

        # Open presentation from path
        prs = Presentation(str(source_path))

    else:
        raise TypeError(f"source must be str, Path, or BytesIO, got {type(source)}")

    # Extract presentation metadata
    try:
        author = prs.core_properties.author or None
        if not file_created and prs.core_properties.created:
            file_created = prs.core_properties.created.isoformat() + "Z"
        if not file_modified and prs.core_properties.modified:
            file_modified = prs.core_properties.modified.isoformat() + "Z"
    except Exception as e:
        print(f"Warning: Could not extract presentation metadata: {e}")
        author = None

    # Initialize extraction
    markdown_parts = []
    slide_markers = {}  # character position -> slide number
    slides_data = []
    all_tables = []
    char_position = 0

    # Iterate through slides
    for slide_num, slide in enumerate(prs.slides, start=1):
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
            "has_notes": False,
            "shape_count": len(slide.shapes),
            "has_table": False,
            "has_images": False,
            "text_length": 0
        }

        # Extract title if exists
        if slide.shapes.title:
            title_text = slide.shapes.title.text.strip()
            if title_text:
                slide_meta["title"] = title_text
                title_md = f"## {title_text}"
                markdown_parts.append(title_md)
                char_position += len(title_md) + 1

        # Extract text from all shapes
        slide_text_parts = []

        for shape in slide.shapes:
            # Handle tables
            if shape.shape_type == MSO_SHAPE_TYPE.TABLE:
                slide_meta["has_table"] = True
                table_md = extract_table_as_markdown(shape.table)
                if table_md:
                    markdown_parts.append(table_md)
                    char_position += len(table_md) + 1

                    # Store table data
                    table_data = extract_table_as_data(shape.table)
                    all_tables.append({
                        "slide_number": slide_num,
                        "rows": len(table_data),
                        "cols": len(table_data[0]) if table_data else 0,
                        "data": table_data
                    })

            # Handle images/pictures
            elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                slide_meta["has_images"] = True
                # For now, just note that there's an image
                # Future: extract image data

            # Handle text shapes
            elif hasattr(shape, "text") and shape.text.strip():
                text = shape.text.strip()
                # Skip if this is the title (already extracted)
                if slide.shapes.title and shape == slide.shapes.title:
                    continue

                slide_text_parts.append(text)

        # Add body text
        if slide_text_parts:
            body_text = "\n\n".join(slide_text_parts)
            markdown_parts.append(body_text)
            char_position += len(body_text) + 1
            slide_meta["text_length"] += len(body_text)

        # Extract presenter notes
        if slide.has_notes_slide:
            try:
                notes_text = slide.notes_slide.notes_text_frame.text.strip()
                if notes_text:
                    slide_meta["has_notes"] = True
                    notes_md = f"\n> **Notes:** {notes_text}"
                    markdown_parts.append(notes_md)
                    char_position += len(notes_md) + 1
            except Exception as e:
                print(f"Warning: Could not extract notes from slide {slide_num}: {e}")

        # Add blank line between slides
        markdown_parts.append("")
        char_position += 1

        # Store slide metadata
        slides_data.append(slide_meta)

    # Combine all markdown parts
    markdown_content = "\n".join(markdown_parts)

    # Build structured data
    structured_data = {
        "total_slides": len(prs.slides),
        "slides": slides_data,
    }

    if all_tables:
        structured_data["tables"] = all_tables

    # Calculate parsing statistics
    total_time = time.time() - start_time
    num_chars = len(markdown_content)
    num_tokens_est = num_chars // 4  # Rough estimate

    # Build the standardized schema
    parsed_document: ParsedDocument = {
        "file_id": str(uuid.uuid4()),
        "file_name": file_name,
        "file_path": file_path,
        "modality": "text",
        "source": source_type,
        "mime_type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "metadata": {
            "size_bytes": file_size,
            "page_count": len(prs.slides),  # slides = pages
            "created_at": file_created,
            "modified_at": file_modified,
            "author": author,
        },
        "content": {
            "raw_text": markdown_content,
            "structured_data": structured_data,
            "images": [],  # Future: extract image metadata
            "captions": [],
            "slide_markers": slide_markers,
        },
        "parsing_summary": {
            "num_chars": num_chars,
            "num_tokens_est": num_tokens_est,
            "num_pages": len(prs.slides),
            "parser": "pptx_parser_v1.0",
            "parsing_time_sec": total_time,
        },
    }

    # Print summary
    print(f"PPTX to Markdown conversion completed in {total_time:.3f}s")
    print(f"Presentation: {file_name}")
    print(f"Total slides: {len(prs.slides)}")
    print(f"Generated {num_chars:,} characters ({num_tokens_est:,} estimated tokens)")
    print(f"Tables found: {len(all_tables)}")
    slides_with_notes = sum(1 for s in slides_data if s["has_notes"])
    print(f"Slides with notes: {slides_with_notes}")

    return parsed_document

"""
ODT (OpenDocument Text) to Markdown parser module.
Converts LibreOffice Writer and other OpenDocument Text files to Markdown format.
"""

import time
from io import BytesIO
from pathlib import Path
from typing import Union, List
from datetime import datetime
import uuid

from odf import text, teletype
from odf.opendocument import load
from odf.table import Table, TableRow, TableCell

from parsers.schemas import ParsedDocument


# MIME type mapping
MIME_TYPES = {
    '.odt': 'application/vnd.oasis.opendocument.text',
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
            # Extract text from all paragraphs in cell
            cell_text = teletype.extractText(cell).strip().replace('\n', ' ')
            row_data.append(cell_text)

        # Format as markdown table row
        markdown_lines.append("| " + " | ".join(row_data) + " |")

        # Add separator after header row (first row)
        if row_idx == 0:
            separator = "| " + " | ".join(["---"] * len(row_data)) + " |"
            markdown_lines.append(separator)

    return "\n".join(markdown_lines)


def convert_odt_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local"
) -> ParsedDocument:
    """
    Converts OpenDocument Text (ODT) to Markdown using odfpy.
    Supports both local file paths and BytesIO streams.

    Args:
        source: Either a file path (str or Path) or BytesIO stream
        file_name: Optional file name
        source_type: Source of the file ("local", "google_drive", "s3", etc.)

    Returns:
        ParsedDocument: Standardized document schema
    """
    start_time = time.time()
    print(f"Starting ODT to Markdown conversion...")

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
        file_name = file_name or "document.odt"

        # Load ODT from stream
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

        # Load ODT from path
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

    # Extract all content
    markdown_parts = []
    tables_data = []

    # Extract headings
    headings = doc.getElementsByType(text.H)
    heading_texts = {}
    for heading in headings:
        level = heading.getAttribute('outlinelevel') or '1'
        level = int(level)
        heading_text = teletype.extractText(heading).strip()
        if heading_text:
            heading_texts[id(heading)] = (level, heading_text)

    # Extract all text elements (paragraphs and headings) in order
    all_elements = doc.getElementsByType(text.P) + doc.getElementsByType(text.H)

    # Process elements in document order
    processed_elements = set()

    for element in doc.text.childNodes:
        if hasattr(element, 'qname'):
            if element.qname == (text.H.qname[0], text.H.qname[1]):
                # Heading
                elem_id = id(element)
                if elem_id in heading_texts and elem_id not in processed_elements:
                    level, heading_text = heading_texts[elem_id]
                    markdown_parts.append(f"{'#' * level} {heading_text}")
                    processed_elements.add(elem_id)

            elif element.qname == (text.P.qname[0], text.P.qname[1]):
                # Paragraph
                para_text = teletype.extractText(element).strip()
                if para_text and id(element) not in processed_elements:
                    markdown_parts.append(para_text)
                    processed_elements.add(id(element))

    # Extract tables
    tables = doc.getElementsByType(Table)
    for table in tables:
        table_markdown = extract_table_as_markdown(table)
        if table_markdown:
            markdown_parts.append("\n" + table_markdown + "\n")

            # Also store table data
            rows = table.getElementsByType(TableRow)
            table_data = []
            for row in rows:
                cells = row.getElementsByType(TableCell)
                row_data = [teletype.extractText(cell).strip() for cell in cells]
                table_data.append(row_data)
            tables_data.append(table_data)

    # Combine all markdown parts
    markdown_content = "\n\n".join(markdown_parts)

    # Calculate statistics
    total_time = time.time() - start_time
    num_chars = len(markdown_content)
    num_tokens_est = num_chars // 4

    # Build structured data
    structured_data = None
    if tables_data:
        structured_data = {
            "tables": tables_data,
            "num_tables": len(tables_data)
        }

    # Build ParsedDocument
    parsed_document: ParsedDocument = {
        "file_id": str(uuid.uuid4()),
        "file_name": file_name,
        "file_path": file_path,
        "modality": "text",
        "source": source_type,
        "mime_type": MIME_TYPES['.odt'],
        "metadata": {
            "size_bytes": file_size,
            "created_at": file_created,
            "modified_at": file_modified,
            "author": author,
        },
        "content": {
            "raw_text": markdown_content,
            "structured_data": structured_data,
            "images": [],
            "captions": [],
        },
        "parsing_summary": {
            "num_chars": num_chars,
            "num_tokens_est": num_tokens_est,
            "parser": "odt_parser_v1.0",
            "parsing_time_sec": total_time,
        },
    }

    # Print summary
    print(f"ODT conversion completed in {total_time:.3f}s")
    print(f"Generated {num_chars:,} characters ({num_tokens_est:,} estimated tokens)")
    if tables_data:
        print(f"Extracted {len(tables_data)} tables")

    return parsed_document

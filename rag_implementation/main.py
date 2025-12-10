"""
Main entry point for file processing.
Routes files to the appropriate parser based on file extension.
"""

from pathlib import Path
from typing import Union, List, Dict, Any
from io import BytesIO

from parsers.schemas import ParsedDocument
from parsers.pdf import convert_pdf_to_markdown
from parsers.pptx import convert_pptx_to_markdown
from parsers.excel_csv import convert_excel_csv_to_markdown
from parsers.code import convert_code_to_markdown
from parsers.text import convert_text_to_markdown
from parsers.odt import convert_odt_to_markdown
from parsers.odp import convert_odp_to_markdown
from parsers.ods import convert_ods_to_markdown
from parsers.rtf import convert_rtf_to_markdown
from chunker import chunk_markdown


# Extension to parser mapping
EXTENSION_PARSER_MAP = {
    # PDF
    '.pdf': convert_pdf_to_markdown,

    # PowerPoint
    '.pptx': convert_pptx_to_markdown,

    # Excel/CSV
    '.xlsx': convert_excel_csv_to_markdown,
    '.xls': convert_excel_csv_to_markdown,
    '.csv': convert_excel_csv_to_markdown,
    '.tsv': convert_excel_csv_to_markdown,

    # Code files
    '.py': convert_code_to_markdown,
    '.js': convert_code_to_markdown,
    '.ts': convert_code_to_markdown,
    '.java': convert_code_to_markdown,
    '.cpp': convert_code_to_markdown,
    '.go': convert_code_to_markdown,
    '.rs': convert_code_to_markdown,
    '.rb': convert_code_to_markdown,

    # Text/Config files
    '.txt': convert_text_to_markdown,
    '.md': convert_text_to_markdown,
    '.log': convert_text_to_markdown,
    '.json': convert_text_to_markdown,
    '.yaml': convert_text_to_markdown,
    '.yml': convert_text_to_markdown,
    '.toml': convert_text_to_markdown,
    '.ini': convert_text_to_markdown,
    '.cfg': convert_text_to_markdown,
    '.conf': convert_text_to_markdown,
    '.env': convert_text_to_markdown,
    '.properties': convert_text_to_markdown,

    # OpenDocument formats
    '.odt': convert_odt_to_markdown,
    '.odp': convert_odp_to_markdown,
    '.ods': convert_ods_to_markdown,

    # RTF
    '.rtf': convert_rtf_to_markdown,
}


def get_supported_extensions() -> List[str]:
    """Returns a list of all supported file extensions."""
    return list(EXTENSION_PARSER_MAP.keys())


def is_supported(file_path: Union[str, Path]) -> bool:
    """Check if a file extension is supported."""
    ext = Path(file_path).suffix.lower()
    return ext in EXTENSION_PARSER_MAP


def parse_file(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local"
) -> ParsedDocument:
    """
    Parse a file and return a ParsedDocument.
    Routes to the appropriate parser based on file extension.

    Args:
        source: File path or BytesIO stream
        file_name: Optional file name (required for BytesIO sources)
        source_type: Source identifier ("local", "s3", "google_drive", etc.)

    Returns:
        ParsedDocument with parsed content

    Raises:
        ValueError: If file extension is not supported
    """
    # Determine file name
    if isinstance(source, (str, Path)):
        file_name = file_name or Path(source).name
    elif file_name is None:
        raise ValueError("file_name is required when source is BytesIO")

    # Get extension
    ext = Path(file_name).suffix.lower()

    # Check if supported
    if ext not in EXTENSION_PARSER_MAP:
        supported = ', '.join(sorted(EXTENSION_PARSER_MAP.keys()))
        raise ValueError(
            f"Unsupported file extension: '{ext}'. "
            f"Supported extensions: {supported}"
        )

    # Get parser and parse
    parser = EXTENSION_PARSER_MAP[ext]
    print(f"\n{'='*60}")
    print(f"Processing: {file_name}")
    print(f"Extension: {ext}")
    print(f"Parser: {parser.__name__}")
    print(f"{'='*60}\n")

    return parser(source, file_name=file_name, source_type=source_type)


def process_file(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local",
    tenant_id: str = "default",
    max_words: int = 350
) -> List[Dict[str, Any]]:
    """
    Process a file: parse it and chunk the content.

    Args:
        source: File path or BytesIO stream
        file_name: Optional file name (required for BytesIO sources)
        source_type: Source identifier
        tenant_id: Tenant identifier for multi-tenancy
        max_words: Maximum words per chunk

    Returns:
        List of chunk dictionaries ready for embedding
    """
    # Parse the file
    parsed_doc = parse_file(source, file_name=file_name, source_type=source_type)

    # Extract content for chunking
    markdown_text = parsed_doc["content"]["raw_text"]

    # Build metadata for chunking
    metadata = {
        "page_markers": parsed_doc["content"].get("page_markers", {}),
        "total_pages": parsed_doc["parsing_summary"].get("num_pages", 1)
    }

    # Chunk the document
    chunks = chunk_markdown(
        markdown_text=markdown_text,
        metadata=metadata,
        file_id=parsed_doc["file_id"],
        tenant_id=tenant_id,
        file_name=parsed_doc["file_name"],
        max_words=max_words
    )

    # Add additional metadata to chunks
    for chunk in chunks:
        chunk["source_type"] = source_type
        chunk["mime_type"] = parsed_doc["mime_type"]
        chunk["modality"] = parsed_doc["modality"]

    print(f"\n{'='*60}")
    print(f"Processing complete!")
    print(f"File: {parsed_doc['file_name']}")
    print(f"Total chunks: {len(chunks)}")
    print(f"{'='*60}\n")

    return chunks


if __name__ == "__main__":
    # Example usage
    import sys

    if len(sys.argv) < 2:
        print("Usage: python3 main.py <file_path>")
        print(f"\nSupported extensions: {', '.join(sorted(get_supported_extensions()))}")
        sys.exit(1)

    file_path = sys.argv[1]

    if not Path(file_path).exists():
        print(f"Error: File not found: {file_path}")
        sys.exit(1)

    if not is_supported(file_path):
        print(f"Error: Unsupported file type: {Path(file_path).suffix}")
        print(f"Supported extensions: {', '.join(sorted(get_supported_extensions()))}")
        sys.exit(1)

    # Process the file
    chunks = process_file(file_path)

    # Print sample of first chunk
    if chunks:
        print("\nFirst chunk sample:")
        print("-" * 40)
        first_chunk = chunks[0]
        print(f"ID: {first_chunk['id']}")
        print(f"Words: {first_chunk['word_count']}")
        print(f"Text preview: {first_chunk['text'][:200]}...")

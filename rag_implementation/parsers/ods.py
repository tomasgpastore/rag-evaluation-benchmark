"""
ODS (OpenDocument Spreadsheet) parser module.
Converts LibreOffice Calc and other OpenDocument Spreadsheet files to Markdown tables.
"""

import time
import pandas as pd
from io import BytesIO
from pathlib import Path
from typing import Union, Optional, List
from datetime import datetime
import uuid

from parsers.schemas import ParsedDocument


# MIME type mapping
MIME_TYPES = {
    '.ods': 'application/vnd.oasis.opendocument.spreadsheet',
}


def convert_ods_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local",
    sheet_name: Union[str, int, List, None] = None,
    max_rows_display: int = 10000
) -> ParsedDocument:
    """
    Converts OpenDocument Spreadsheet (ODS) files to Markdown tables.
    Supports both local file paths and BytesIO streams.

    Args:
        source: Either a file path (str or Path) or BytesIO stream
        file_name: Optional file name
        source_type: Source of the file ("local", "google_drive", "s3", etc.)
        sheet_name: Which sheets to parse (None = all sheets)
        max_rows_display: Maximum rows to include in markdown

    Returns:
        ParsedDocument: Standardized document schema
    """
    start_time = time.time()
    print(f"Starting ODS parsing with pandas...")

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
        file_name = file_name or "spreadsheet.ods"

    elif isinstance(source, (str, Path)):
        source_path = Path(source)
        file_path = str(source_path.absolute())
        file_name = file_name or source_path.name

        # Get file stats
        stat = source_path.stat()
        file_size = stat.st_size
        file_created = datetime.fromtimestamp(stat.st_ctime).isoformat() + "Z"
        file_modified = datetime.fromtimestamp(stat.st_mtime).isoformat() + "Z"

    else:
        raise TypeError(f"source must be str, Path, or BytesIO, got {type(source)}")

    # Initialize extraction variables
    markdown_parts = []
    structured_data = {}
    total_rows = 0
    total_cols = 0

    try:
        # Read all sheets or specific sheet using pandas with odf engine
        print(f"Reading ODS file with pandas (odf engine)...")
        sheets_dict = pd.read_excel(
            source,
            sheet_name=sheet_name,
            engine='odf'  # Use odfpy engine for ODS files
        )

        # If sheet_name was specified and returned a single DataFrame
        if isinstance(sheets_dict, pd.DataFrame):
            sheets_dict = {sheet_name or "Sheet1": sheets_dict}

        # Add file header
        markdown_parts.append(f"# Data: {file_name}\n")

        # Process each sheet
        sheets_data = []
        sheet_names = []

        for sheet_name_key, df in sheets_dict.items():
            sheet_names.append(sheet_name_key)
            print(f"  Processing sheet: {sheet_name_key} ({len(df)} rows, {len(df.columns)} columns)")

            # Add sheet header
            markdown_parts.append(f"## Sheet: {sheet_name_key}\n")

            # Handle large DataFrames
            df_display = df
            is_truncated = False
            if len(df) > max_rows_display:
                df_display = df.head(max_rows_display)
                is_truncated = True
                markdown_parts.append(f"*Note: Showing first {max_rows_display} of {len(df)} rows*\n")

            # Convert to markdown table
            try:
                table_md = df_display.to_markdown(index=False)
                markdown_parts.append(table_md)
            except Exception as e:
                print(f"Warning: Could not convert sheet '{sheet_name_key}' to markdown: {e}")
                markdown_parts.append(f"*Error converting table to markdown: {e}*")
                table_md = None

            # Add summary
            markdown_parts.append(f"\n**Rows:** {len(df):,} | **Columns:** {len(df.columns)}\n")

            # Store structured data for this sheet
            sheet_data = {
                "sheet_name": sheet_name_key,
                "rows": len(df),
                "columns": len(df.columns),
                "column_names": df.columns.tolist(),
                "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
            }

            # Store actual data (limit for very large datasets)
            if len(df) <= 1000:
                sheet_data["data"] = df.to_dict('records')
            else:
                # For large datasets, just store sample and summary stats
                sheet_data["data_sample"] = df.head(100).to_dict('records')
                sheet_data["summary_stats"] = df.describe(include='all').to_dict()

            sheets_data.append(sheet_data)
            total_rows += len(df)
            total_cols = max(total_cols, len(df.columns))

        # Build structured data
        structured_data = {
            "file_type": "ods",
            "total_sheets": len(sheets_dict),
            "sheet_names": sheet_names,
            "total_rows": total_rows,
            "total_columns": total_cols,
            "sheets": sheets_data
        }

    except Exception as e:
        print(f"Error parsing ODS file: {e}")
        markdown_parts.append(f"# Error parsing {file_name}\n\n{str(e)}")
        structured_data = {"error": str(e)}

    # Combine all markdown parts
    markdown_content = "\n".join(markdown_parts)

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
        "mime_type": MIME_TYPES['.ods'],
        "metadata": {
            "size_bytes": file_size,
            "created_at": file_created,
            "modified_at": file_modified,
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
            "parser": "ods_parser_v1.0",
            "parsing_time_sec": total_time,
        },
    }

    # Print summary
    print(f"ODS conversion completed in {total_time:.3f}s")
    print(f"Generated {num_chars:,} characters ({num_tokens_est:,} estimated tokens)")
    if "total_sheets" in structured_data:
        print(f"Processed {structured_data['total_sheets']} sheets with {total_rows:,} total rows")

    return parsed_document

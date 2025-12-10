"""
Excel and CSV parser module.
Converts spreadsheet files to Markdown tables with structured data extraction.
"""

import time
import pandas as pd
from io import BytesIO
from pathlib import Path
from typing import Union, Optional, List, Dict, Any
from datetime import datetime
import uuid

from parsers.schemas import ParsedDocument


# MIME type mappings
MIME_TYPES = {
    '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    '.xls': 'application/vnd.ms-excel',
    '.csv': 'text/csv',
    '.tsv': 'text/tab-separated-values',
}


def convert_excel_csv_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local",
    sheet_name: Union[str, int, List, None] = None,
    max_rows_display: int = 10000  # Limit for very large files
) -> ParsedDocument:
    """
    Converts Excel/CSV files to Markdown tables with structured data.
    Supports both local file paths and BytesIO streams.
    Returns a standardized ParsedDocument schema.

    Args:
        source: Either a file path (str or Path) or BytesIO stream containing Excel/CSV data
        file_name: Optional file name (extracted from path if not provided)
        source_type: Source of the file ("local", "google_drive", "s3", etc.)
        sheet_name: For Excel files - which sheets to parse (None = all sheets)
        max_rows_display: Maximum rows to include in markdown (for very large files)

    Returns:
        ParsedDocument: Standardized document schema with extracted content and metadata

    Supported formats:
        - Excel: .xlsx, .xls (multiple sheets)
        - CSV: .csv (single table)
        - TSV: .tsv (tab-separated values)

    Examples:
        # From local Excel file
        doc = convert_excel_csv_to_markdown("/path/to/data.xlsx")

        # From CSV stream (e.g., from S3)
        with open("data.csv", "rb") as f:
            stream = BytesIO(f.read())
        doc = convert_excel_csv_to_markdown(stream, file_name="data.csv", source_type="s3")

        # Parse specific Excel sheet
        doc = convert_excel_csv_to_markdown("data.xlsx", sheet_name="Sales")
    """
    start_time = time.time()
    print(f"Starting Excel/CSV parsing with pandas...")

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
            file_name = "data.xlsx"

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

    else:
        raise TypeError(f"source must be str, Path, or BytesIO, got {type(source)}")

    # Determine file extension and MIME type
    file_ext = Path(file_name).suffix.lower()
    mime_type = MIME_TYPES.get(file_ext, 'application/octet-stream')

    # Initialize extraction variables
    markdown_parts = []
    structured_data = {}
    total_rows = 0
    total_cols = 0

    # Parse based on file type
    if file_ext in ['.xlsx', '.xls']:
        # Excel file - potentially multiple sheets
        print(f"Parsing as Excel file ({file_ext})...")

        try:
            # Read all sheets or specific sheet
            sheets_dict = pd.read_excel(
                source,
                sheet_name=sheet_name,
                engine='openpyxl' if file_ext == '.xlsx' else None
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
                "file_type": "excel",
                "total_sheets": len(sheets_dict),
                "sheet_names": sheet_names,
                "total_rows": total_rows,
                "total_columns": total_cols,
                "sheets": sheets_data
            }

        except Exception as e:
            print(f"Error parsing Excel file: {e}")
            markdown_parts.append(f"# Error parsing {file_name}\n\n{str(e)}")
            structured_data = {"error": str(e)}

    elif file_ext in ['.csv', '.tsv']:
        # CSV/TSV file - single table
        print(f"Parsing as {'TSV' if file_ext == '.tsv' else 'CSV'} file...")

        try:
            # Read CSV/TSV
            sep = '\t' if file_ext == '.tsv' else ','
            df = pd.read_csv(source, sep=sep)

            print(f"  Loaded {len(df)} rows, {len(df.columns)} columns")

            # Add file header
            markdown_parts.append(f"# Data: {file_name}\n")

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
                print(f"Warning: Could not convert to markdown: {e}")
                markdown_parts.append(f"*Error converting table to markdown: {e}*")

            # Add summary
            markdown_parts.append(f"\n**Rows:** {len(df):,} | **Columns:** {len(df.columns)}\n")

            # Store structured data
            structured_data = {
                "file_type": "csv" if file_ext == '.csv' else "tsv",
                "rows": len(df),
                "columns": len(df.columns),
                "column_names": df.columns.tolist(),
                "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
            }

            # Store actual data (limit for very large datasets)
            if len(df) <= 1000:
                structured_data["data"] = df.to_dict('records')
            else:
                # For large datasets, just store sample and summary stats
                structured_data["data_sample"] = df.head(100).to_dict('records')
                structured_data["summary_stats"] = df.describe(include='all').to_dict()

            total_rows = len(df)
            total_cols = len(df.columns)

        except Exception as e:
            print(f"Error parsing CSV/TSV file: {e}")
            markdown_parts.append(f"# Error parsing {file_name}\n\n{str(e)}")
            structured_data = {"error": str(e)}
            total_rows = 0
            total_cols = 0

    else:
        raise ValueError(f"Unsupported file extension: {file_ext}. Supported: .xlsx, .xls, .csv, .tsv")

    # Combine all markdown parts
    markdown_content = "\n".join(markdown_parts)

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
        "mime_type": mime_type,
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
            "parser": "excel_csv_parser_v1.0",
            "parsing_time_sec": total_time,
        },
    }

    # Print summary
    print(f"Excel/CSV parsing completed in {total_time:.3f}s")
    print(f"File: {file_name} ({mime_type})")
    print(f"Total data: {total_rows:,} rows x {total_cols} columns")
    print(f"Generated {num_chars:,} characters ({num_tokens_est:,} estimated tokens)")

    if file_ext in ['.xlsx', '.xls']:
        print(f"Sheets processed: {structured_data.get('total_sheets', 0)}")

    return parsed_document


# =============================================================================
# Backward Compatibility Wrappers
# =============================================================================

def convert_excel_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local",
    sheet_name: Union[str, int, List, None] = None,
    max_rows_display: int = 10000
) -> ParsedDocument:
    """
    Backward compatibility wrapper for Excel files.
    Calls the unified convert_excel_csv_to_markdown function.
    """
    return convert_excel_csv_to_markdown(
        source=source,
        file_name=file_name,
        source_type=source_type,
        sheet_name=sheet_name,
        max_rows_display=max_rows_display
    )


def convert_csv_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local",
    max_rows_display: int = 10000
) -> ParsedDocument:
    """
    Backward compatibility wrapper for CSV/TSV files.
    Calls the unified convert_excel_csv_to_markdown function.
    """
    return convert_excel_csv_to_markdown(
        source=source,
        file_name=file_name,
        source_type=source_type,
        sheet_name=None,
        max_rows_display=max_rows_display
    )

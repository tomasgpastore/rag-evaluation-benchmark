"""
Parsers module.
Exports all parser functions for different file types.
"""

from parsers.pdf import convert_pdf_to_markdown
from parsers.pptx import convert_pptx_to_markdown
from parsers.excel_csv import convert_excel_csv_to_markdown, convert_excel_to_markdown, convert_csv_to_markdown
from parsers.code import convert_code_to_markdown
from parsers.text import convert_text_to_markdown
from parsers.odt import convert_odt_to_markdown
from parsers.odp import convert_odp_to_markdown
from parsers.ods import convert_ods_to_markdown
from parsers.rtf import convert_rtf_to_markdown
from parsers.schemas import ParsedDocument, FileMetadata, FileContent, ParsingSummary

__all__ = [
    # Main parsers
    "convert_pdf_to_markdown",
    "convert_pptx_to_markdown",
    "convert_excel_csv_to_markdown",
    "convert_excel_to_markdown",
    "convert_csv_to_markdown",
    "convert_code_to_markdown",
    "convert_text_to_markdown",
    "convert_odt_to_markdown",
    "convert_odp_to_markdown",
    "convert_ods_to_markdown",
    "convert_rtf_to_markdown",
    # Schemas
    "ParsedDocument",
    "FileMetadata",
    "FileContent",
    "ParsingSummary",
]

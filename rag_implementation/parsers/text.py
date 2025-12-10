"""
Text and structured text file parser module.
Handles plain text, markdown, logs, and structured formats (JSON, YAML, TOML, INI).
"""

import time
import json
import yaml
import configparser
from io import BytesIO, StringIO
from pathlib import Path
from typing import Union, Optional, Dict, Any
from datetime import datetime
import uuid
import sys

# Import chardet for encoding detection
try:
    import chardet
except ImportError:
    chardet = None

# Import tomllib (Python 3.11+) or tomli (fallback)
if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None

from parsers.schemas import ParsedDocument


# MIME type mappings
MIME_TYPES = {
    '.txt': 'text/plain',
    '.md': 'text/markdown',
    '.log': 'text/plain',
    '.json': 'application/json',
    '.yaml': 'application/x-yaml',
    '.yml': 'application/x-yaml',
    '.toml': 'application/toml',
    '.ini': 'text/plain',
    '.cfg': 'text/plain',
    '.conf': 'text/plain',
    '.properties': 'text/plain',
    '.env': 'text/plain',
}


def detect_encoding(file_bytes: bytes) -> str:
    """
    Detect file encoding using chardet.
    Falls back to utf-8 if chardet is not available or detection fails.
    """
    if chardet is None:
        return 'utf-8'

    result = chardet.detect(file_bytes)
    encoding = result.get('encoding', 'utf-8')
    confidence = result.get('confidence', 0)

    # If confidence is very low, default to utf-8
    if confidence < 0.5:
        return 'utf-8'

    return encoding or 'utf-8'


def parse_json(text: str) -> Optional[Dict[str, Any]]:
    """Parse JSON content into structured data."""
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        print(f"Warning: JSON parsing failed: {e}")
        return None


def parse_yaml(text: str) -> Optional[Any]:
    """Parse YAML content into structured data."""
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as e:
        print(f"Warning: YAML parsing failed: {e}")
        return None


def parse_toml(text: str) -> Optional[Dict[str, Any]]:
    """Parse TOML content into structured data."""
    if tomllib is None:
        print("Warning: TOML parsing requires tomllib (Python 3.11+) or tomli package")
        return None

    try:
        # tomllib requires bytes, not string
        return tomllib.loads(text)
    except Exception as e:
        print(f"Warning: TOML parsing failed: {e}")
        return None


def parse_ini(text: str) -> Optional[Dict[str, Dict[str, str]]]:
    """Parse INI/CFG config file into structured data."""
    try:
        parser = configparser.ConfigParser()
        parser.read_string(text)

        # Convert to nested dict
        result = {}
        for section in parser.sections():
            result[section] = dict(parser.items(section))

        # Also include DEFAULT section if it has values
        if parser.defaults():
            result['DEFAULT'] = dict(parser.defaults())

        return result
    except configparser.Error as e:
        print(f"Warning: INI parsing failed: {e}")
        return None


def parse_env(text: str) -> Optional[Dict[str, str]]:
    """Parse .env file into key-value pairs."""
    try:
        result = {}
        for line in text.splitlines():
            line = line.strip()
            # Skip comments and empty lines
            if not line or line.startswith('#'):
                continue
            # Parse KEY=VALUE format
            if '=' in line:
                key, value = line.split('=', 1)
                result[key.strip()] = value.strip().strip('"').strip("'")
        return result
    except Exception as e:
        print(f"Warning: ENV parsing failed: {e}")
        return None


def parse_properties(text: str) -> Optional[Dict[str, str]]:
    """Parse .properties file (Java-style) into key-value pairs."""
    try:
        result = {}
        for line in text.splitlines():
            line = line.strip()
            # Skip comments and empty lines
            if not line or line.startswith('#') or line.startswith('!'):
                continue
            # Parse key=value or key:value format
            if '=' in line:
                key, value = line.split('=', 1)
                result[key.strip()] = value.strip()
            elif ':' in line:
                key, value = line.split(':', 1)
                result[key.strip()] = value.strip()
        return result
    except Exception as e:
        print(f"Warning: Properties parsing failed: {e}")
        return None


def format_structured_data_as_markdown(data: Any, file_ext: str) -> str:
    """
    Convert structured data to formatted markdown.
    This provides a human-readable text representation.
    """
    if data is None:
        return ""

    # For JSON/YAML/TOML, pretty-print as code block
    if file_ext in ['.json', '.yaml', '.yml', '.toml']:
        try:
            formatted = json.dumps(data, indent=2, ensure_ascii=False)
            return f"```json\n{formatted}\n```"
        except:
            return f"```\n{str(data)}\n```"

    # For INI/ENV/Properties, format as key-value pairs
    elif file_ext in ['.ini', '.cfg', '.conf', '.env', '.properties']:
        lines = []
        if isinstance(data, dict):
            for key, value in data.items():
                if isinstance(value, dict):
                    lines.append(f"## {key}")
                    for k, v in value.items():
                        lines.append(f"- `{k}`: {v}")
                else:
                    lines.append(f"- `{key}`: {value}")
        return '\n'.join(lines)

    return str(data)


def convert_text_to_markdown(
    source: Union[str, Path, BytesIO],
    file_name: str = None,
    source_type: str = "local"
) -> ParsedDocument:
    """
    Converts text files to structured format with markdown representation.
    Supports plain text, markdown, logs, JSON, YAML, TOML, INI, ENV, and properties files.

    Args:
        source: Either a file path (str or Path) or BytesIO stream containing text data
        file_name: Optional file name (extracted from path if not provided)
        source_type: Source of the file ("local", "google_drive", "s3", etc.)

    Returns:
        ParsedDocument: Standardized document schema with extracted content and metadata

    Supported formats:
        - Plain text: .txt, .md, .log
        - Structured: .json, .yaml, .yml, .toml
        - Config: .ini, .cfg, .conf, .env, .properties
    """
    start_time = time.time()

    # Determine file path and metadata based on source type
    file_path = None
    file_size = None
    file_created = None
    file_modified = None
    file_bytes = None

    if isinstance(source, BytesIO):
        # Get bytes from stream
        source.seek(0)
        file_bytes = source.read()
        source.seek(0)

        file_size = len(file_bytes)

        # Use provided file_name or default
        if file_name is None:
            file_name = "document.txt"

    elif isinstance(source, (str, Path)):
        # Open from file path
        source_path = Path(source)

        # Extract file metadata from filesystem
        file_path = str(source_path.absolute())
        file_name = file_name or source_path.name

        # Read file bytes
        with open(source_path, 'rb') as f:
            file_bytes = f.read()

        # Get file stats
        stat = source_path.stat()
        file_size = stat.st_size
        file_created = datetime.fromtimestamp(stat.st_ctime).isoformat() + "Z"
        file_modified = datetime.fromtimestamp(stat.st_mtime).isoformat() + "Z"

    else:
        raise TypeError(f"source must be str, Path, or BytesIO, got {type(source)}")

    # Detect encoding and decode text
    encoding = detect_encoding(file_bytes)
    print(f"Detected encoding: {encoding}")

    try:
        text_content = file_bytes.decode(encoding)
    except UnicodeDecodeError:
        # Fallback to utf-8 with error handling
        print(f"Warning: Failed to decode with {encoding}, falling back to utf-8 with error handling")
        text_content = file_bytes.decode('utf-8', errors='replace')

    # Determine file extension and MIME type
    file_ext = Path(file_name).suffix.lower()
    mime_type = MIME_TYPES.get(file_ext, 'text/plain')

    # Parse structured data based on file type
    structured_data = None
    raw_text = text_content  # Default: use original text

    if file_ext == '.json':
        print("Parsing as JSON...")
        structured_data = parse_json(text_content)
        if structured_data:
            raw_text = format_structured_data_as_markdown(structured_data, file_ext)

    elif file_ext in ['.yaml', '.yml']:
        print("Parsing as YAML...")
        structured_data = parse_yaml(text_content)
        if structured_data:
            raw_text = format_structured_data_as_markdown(structured_data, file_ext)

    elif file_ext == '.toml':
        print("Parsing as TOML...")
        structured_data = parse_toml(text_content)
        if structured_data:
            raw_text = format_structured_data_as_markdown(structured_data, file_ext)

    elif file_ext in ['.ini', '.cfg', '.conf']:
        print("Parsing as INI/CFG...")
        structured_data = parse_ini(text_content)
        if structured_data:
            raw_text = format_structured_data_as_markdown(structured_data, file_ext)

    elif file_ext == '.env':
        print("Parsing as ENV...")
        structured_data = parse_env(text_content)
        if structured_data:
            raw_text = format_structured_data_as_markdown(structured_data, file_ext)

    elif file_ext == '.properties':
        print("Parsing as Properties...")
        structured_data = parse_properties(text_content)
        if structured_data:
            raw_text = format_structured_data_as_markdown(structured_data, file_ext)

    elif file_ext == '.md':
        print("Processing as Markdown...")
        # Markdown is already in the right format
        raw_text = text_content

    elif file_ext in ['.txt', '.log']:
        print("Processing as plain text...")
        # Plain text - keep as is, maybe wrap in code block for logs
        if file_ext == '.log':
            raw_text = f"```log\n{text_content}\n```"
        else:
            raw_text = text_content

    else:
        print(f"Processing as plain text (unknown extension: {file_ext})...")
        raw_text = text_content

    # Calculate parsing statistics
    total_time = time.time() - start_time
    num_chars = len(text_content)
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
            "raw_text": raw_text,
            "structured_data": structured_data,
            "images": [],
            "captions": [],
        },
        "parsing_summary": {
            "num_chars": num_chars,
            "num_tokens_est": num_tokens_est,
            "parser": "text_parser_v1.0",
            "parsing_time_sec": total_time,
        },
    }

    # Print summary
    print(f"Text parsing completed in {total_time:.3f}s")
    print(f"File: {file_name} ({mime_type})")
    print(f"Size: {num_chars:,} characters ({num_tokens_est:,} estimated tokens)")
    if structured_data:
        print(f"Structured data extracted: {type(structured_data).__name__}")

    return parsed_document

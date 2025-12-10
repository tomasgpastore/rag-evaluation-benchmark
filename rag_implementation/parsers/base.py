"""
Base parser protocol.
Defines the standard interface that all parsers must implement.
"""

from typing import Protocol
from parsers.schemas import ParsedDocument


class ParserProtocol(Protocol):
    """Protocol for file parsers."""

    def parse(self, file_path: str) -> ParsedDocument:
        """Parse a file and return structured document."""
        ...

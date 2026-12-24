
from pathlib import Path

from dms.services.ingestion.parsers.base import DocumentParser
from dms.services.ingestion.parsers.pdf_parser import PDFParser
from dms.services.ingestion.parsers.docx_parser import DOCXParser
from dms.services.ingestion.parsers.txt_parser import TXTParser


class ParserFactory:
    """Select the appropriate parser for a document."""

    _parsers = {
        ".pdf": PDFParser,
        ".docx": DOCXParser,
        ".txt": TXTParser,
    }

    @classmethod
    def get_parser(cls, file_path: str) -> DocumentParser:

        extension = Path(file_path).suffix.lower()

        parser_class = cls._parsers.get(extension)

        if parser_class is None:
            raise ValueError(
                f"Unsupported document format: {extension}"
            )

        return parser_class()

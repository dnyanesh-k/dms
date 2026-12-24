
from pathlib import Path

from dms.services.ingestion.parsers.base import (
    DocumentParser,
    ParsedDocument,
    ParsedPage,
)


class TXTParser(DocumentParser):
    """Extract text from TXT documents."""

    def parse(self, file_path: str) -> ParsedDocument:

        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(
                f"TXT file not found: {file_path}"
            )

        if path.suffix.lower() != ".txt":
            raise ValueError("TXTParser only supports TXT files.")

        text = path.read_text(encoding="utf-8-sig").strip()

        warnings = []

        if not text:
            warnings.append("TXT file contains no extractable text.")

        page = ParsedPage(
            page_number=1,
            text=text,
        )

        return ParsedDocument(
            file_name=path.name,
            file_type="txt",
            pages=[page],
            metadata={
                "encoding": "utf-8-sig",
                "file_size_bytes": path.stat().st_size,
            },
            warnings=warnings,
        )

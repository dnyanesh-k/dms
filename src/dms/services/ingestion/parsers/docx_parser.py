
from pathlib import Path

from docx import Document as WordDocument

from dms.services.ingestion.parsers.base import (
    DocumentParser,
    ParsedDocument,
    ParsedPage,
)


class DOCXParser(DocumentParser):
    """Extract text and metadata from DOCX documents."""

    def parse(self, file_path: str) -> ParsedDocument:

        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(
                f"DOCX file not found: {file_path}"
            )

        if path.suffix.lower() != ".docx":
            raise ValueError("DOCXParser only supports DOCX files.")

        document = WordDocument(path)

        paragraphs = []
        warnings = []

        for paragraph in document.paragraphs:

            text = paragraph.text.strip()

            if not text:
                continue

            paragraphs.append({
                "text": text,
                "style": paragraph.style.name if paragraph.style else None,
            })

        # Preserve paragraph order and heading information.
        full_text = "\n\n".join(
            paragraph["text"] for paragraph in paragraphs
        )

        pages = [
            ParsedPage(
                page_number=1,
                text=full_text,
                metadata={
                    "paragraphs": paragraphs,
                },
            )
        ]

        if not full_text:
            warnings.append(
                "DOCX contains no extractable paragraph text."
            )

        properties = document.core_properties

        metadata = {
            "title": properties.title,
            "author": properties.author,
            "subject": properties.subject,
            "keywords": properties.keywords,
            "created": (
                properties.created.isoformat()
                if properties.created else None
            ),
            "modified": (
                properties.modified.isoformat()
                if properties.modified else None
            ),
            "paragraph_count": len(paragraphs),
        }

        return ParsedDocument(
            file_name=path.name,
            file_type="docx",
            pages=pages,
            metadata=metadata,
            warnings=warnings,
        )

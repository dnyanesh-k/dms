#Understand what this parser does
# 1. Opens the PDF using PyMuPDF.
# 2. Checks whether the file is encrypted.
# 3. Extracts document-level metadata.
# 4. Extracts text page by page.
# 5. Preserves page numbers for future RAG citations.
# 6. Records warnings when pages contain no extractable text.

from pathlib import Path

import pymupdf

from dms.services.ingestion.parsers.base import (
    DocumentParser,
    ParsedDocument,
    ParsedPage,
)


class PDFParser(DocumentParser):
    """Extract text and metadata from PDF documents."""

    def parse(self, file_path: str) -> ParsedDocument:

        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(
                f"PDF file not found: {file_path}"
            )

        if path.suffix.lower() != ".pdf":
            raise ValueError("PDFParser only supports PDF files.")

        pages = []
        warnings = []

        with pymupdf.open(path) as pdf:

            if pdf.is_encrypted:
                raise ValueError("Encrypted PDF files are not supported.")

            metadata = pdf.metadata or {}

            for page_index, page in enumerate(pdf):

                text = page.get_text("text").strip()

                if not text:
                    warnings.append(
                        f"Page {page_index + 1} contains no extractable text."
                    )

                pages.append(
                    ParsedPage(
                        page_number=page_index + 1,
                        text=text,
                    )
                )

            document_metadata = {
                "title": metadata.get("title"),
                "author": metadata.get("author"),
                "subject": metadata.get("subject"),
                "creator": metadata.get("creator"),
                "producer": metadata.get("producer"),
                "creation_date": metadata.get("creationDate"),
                "modification_date": metadata.get("modDate"),
            }

        return ParsedDocument(
            file_name=path.name,
            file_type="pdf",
            pages=pages,
            metadata=document_metadata,
            warnings=warnings,
        )


from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ParsedPage:
    """Represents extracted content from a document page."""

    page_number: int
    text: str
    metadata: dict = field(default_factory=dict)


@dataclass
class ParsedDocument:
    """Standard output produced by every document parser."""

    file_name: str
    file_type: str
    pages: list[ParsedPage]

    metadata: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        """Combine text from all pages."""

        return "\n\n".join(
            page.text for page in self.pages if page.text.strip()
        )

    @property
    def total_pages(self) -> int:
        return len(self.pages)

    @property
    def total_characters(self) -> int:
        return len(self.full_text)


class DocumentParser(ABC):
    """Base interface for all document parsers."""

    @abstractmethod
    def parse(self, file_path: str) -> ParsedDocument:
        """Extract text and metadata from a document."""
        raise NotImplementedError

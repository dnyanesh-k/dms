
import pytest

from dms.services.ingestion.parsers import (
    PDFParser,
    DOCXParser,
    TXTParser,
    ParserFactory,
)


@pytest.mark.parametrize(
    "file_path, expected_parser",
    [
        ("document.pdf", PDFParser),
        ("document.docx", DOCXParser),
        ("document.txt", TXTParser),
        ("DOCUMENT.PDF", PDFParser),
    ],
)
def test_parser_factory_returns_correct_parser(
    file_path,
    expected_parser,
):

    parser = ParserFactory.get_parser(file_path)

    assert isinstance(parser, expected_parser)


def test_parser_factory_rejects_unsupported_format():

    with pytest.raises(ValueError, match="Unsupported document format"):
        ParserFactory.get_parser("document.xlsx")

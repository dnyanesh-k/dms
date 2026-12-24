
from dms.services.ingestion.parsers import TXTParser


def test_txt_parser_extracts_document(tmp_path):

    file_path = tmp_path / "sample.txt"

    file_path.write_text(
        "Document Management System\n\n"
        "This is a sample text document.\n"
        "It contains multiple paragraphs.",
        encoding="utf-8",
    )

    parser = TXTParser()
    result = parser.parse(str(file_path))

    assert result.file_type == "txt"
    assert result.total_pages == 1
    assert result.total_characters > 0
    assert "Document Management System" in result.full_text

    print("\nExtracted text:")
    print(result.full_text)
    print("\nMetadata:", result.metadata)

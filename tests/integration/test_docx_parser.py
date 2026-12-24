
from dms.services.ingestion.parsers import DOCXParser


def test_docx_parser_extracts_document():

    parser = DOCXParser()

    result = parser.parse(
        "tests/fixtures/sample.docx"
    )

    assert result.file_type == "docx"
    assert result.total_pages == 1
    assert result.total_characters > 0

    print("\nCharacters:", result.total_characters)
    print("Metadata:", result.metadata)
    print("Warnings:", result.warnings)
    print("\nExtracted text:")
    print(result.full_text[:1000])

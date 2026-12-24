
from dms.services.ingestion.parsers import PDFParser


def test_pdf_parser_extracts_document():

    parser = PDFParser()

    result = parser.parse("tests/fixtures/sample.pdf")

    assert result.file_type == "pdf"
    assert result.file_name == "sample.pdf"
    assert result.total_pages > 0
    assert result.total_characters > 0

    print("\nPages:", result.total_pages)
    print("Characters:", result.total_characters)
    print("Metadata:", result.metadata)
    print("Warnings:", result.warnings)
    print("\nFirst 500 characters:")
    print(result.full_text[:500])

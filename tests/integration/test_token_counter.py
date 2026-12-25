
"""Test token counting."""

from dms.services.ingestion.chunking.token_counter import TokenCounter


def test_token_counter():
    counter = TokenCounter()

    assert counter.count("Hello world") > 0
    assert counter.count("") == 0


def test_encode_decode():
    counter = TokenCounter()
    text = "Document processing with semantic chunking."

    assert counter.decode(counter.encode(text)) == text


def test_longer_text_has_more_tokens():
    counter = TokenCounter()

    assert counter.count("Hello world " * 100) > counter.count("Hello world")

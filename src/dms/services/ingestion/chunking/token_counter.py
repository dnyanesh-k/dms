
"""Count tokens using the configured tokenizer."""

import tiktoken


class TokenCounter:
    """Count and encode text for chunk-size control."""

    def __init__(self, tokenizer=None, encoding_name="cl100k_base"):
        self.tokenizer = tokenizer
        self.encoding = (
            tiktoken.get_encoding(encoding_name)
            if tokenizer is None else None
        )

    def encode(self, text: str) -> list[int]:
        """Convert text into token IDs."""
        if self.tokenizer is not None:
            return self.tokenizer.encode(text, add_special_tokens=False)

        return self.encoding.encode(text)

    def decode(self, tokens: list[int]) -> str:
        """Convert token IDs back into text."""
        if self.tokenizer is not None:
            return self.tokenizer.decode(tokens, skip_special_tokens=True)

        return self.encoding.decode(tokens)

    def count(self, text: str) -> int:
        """Return the number of tokens."""
        return len(self.encode(text))

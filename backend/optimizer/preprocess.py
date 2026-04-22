"""Text preprocessing / normalization before compression."""

from __future__ import annotations

import re


def preprocess(text: str) -> str:
    """Clean and normalize input text before compression strategies run."""
    # Collapse multiple whitespace / newlines
    text = re.sub(r'\s+', ' ', text).strip()
    # Normalize common unicode quotes / dashes
    text = text.replace('\u2018', "'").replace('\u2019', "'")
    text = text.replace('\u201c', '"').replace('\u201d', '"')
    text = text.replace('\u2013', '-').replace('\u2014', '-')
    return text

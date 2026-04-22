from typing import List, Optional

from pydantic import BaseModel


class OptimizeRequest(BaseModel):
    text: str
    strategy: Optional[str] = None  # "mild" | "spaceman" | "extreme" | "command" | None (auto)
    tokenizer: str = "cl100k_base"
    similarity_threshold: float = 0.7


class VariantResult(BaseModel):
    strategy: str
    text: str
    token_count: int
    similarity: float


class OptimizeResponse(BaseModel):
    original_text: str
    original_token_count: int
    variants: List[VariantResult]
    best: VariantResult
    savings_percent: float


class TestPromptRequest(BaseModel):
    text: str
    model: str


class TestPromptResponse(BaseModel):
    content: str
    model: str

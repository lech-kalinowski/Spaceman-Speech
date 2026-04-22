"""Main orchestrator: run all strategies, score, select best variant."""

from typing import List, Optional

from backend.models import OptimizeResponse, VariantResult
from backend.optimizer.preprocess import preprocess
from backend.optimizer.scorer import count_tokens, compute_similarity
from backend.optimizer.strategies import STRATEGY_MAP


def optimize(
    text: str,
    strategy: Optional[str] = None,
    tokenizer_name: str = "cl100k_base",
    similarity_threshold: float = 0.7,
    nlp=None,
    embed_model=None,
) -> OptimizeResponse:
    """Run compression strategies, score variants, select best."""

    cleaned = preprocess(text)
    original_tokens = count_tokens(cleaned, tokenizer_name)

    # Pick which strategies to run
    if strategy and strategy in STRATEGY_MAP:
        strategies_to_run = {strategy: STRATEGY_MAP[strategy]}
    else:
        strategies_to_run = STRATEGY_MAP

    # Run each strategy and score
    variants: list[VariantResult] = []
    for name, fn in strategies_to_run.items():
        compressed = fn(cleaned, nlp)
        token_count = count_tokens(compressed, tokenizer_name)
        similarity = compute_similarity(cleaned, compressed, embed_model)
        variants.append(VariantResult(
            strategy=name,
            text=compressed,
            token_count=token_count,
            similarity=round(similarity, 3),
        ))

    # Select best: lowest token count among those above similarity threshold
    eligible = [v for v in variants if v.similarity >= similarity_threshold]
    if not eligible:
        # Fallback: pick least-bad option (highest similarity)
        eligible = sorted(variants, key=lambda v: v.similarity, reverse=True)[:1]

    best = min(eligible, key=lambda v: v.token_count)

    # Calculate savings
    if original_tokens > 0:
        savings = round((1 - best.token_count / original_tokens) * 100, 1)
    else:
        savings = 0.0

    return OptimizeResponse(
        original_text=cleaned,
        original_token_count=original_tokens,
        variants=variants,
        best=best,
        savings_percent=savings,
    )

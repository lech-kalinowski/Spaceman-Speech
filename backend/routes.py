from __future__ import annotations

from fastapi import APIRouter

from backend import app as app_module
from backend.models import OptimizeRequest, OptimizeResponse
from backend.optimizer.pipeline import optimize

router = APIRouter()


@router.get("/health")
async def health():
    return {
        "status": "ok",
        "spacy_loaded": app_module.nlp is not None,
        "embedder_loaded": app_module.embed_model is not None,
    }


@router.post("/optimize", response_model=OptimizeResponse)
async def optimize_prompt(req: OptimizeRequest):
    return optimize(
        text=req.text,
        strategy=req.strategy,
        tokenizer_name=req.tokenizer,
        similarity_threshold=req.similarity_threshold,
        nlp=app_module.nlp,
        embed_model=app_module.embed_model,
    )

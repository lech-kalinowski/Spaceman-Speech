from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException

from backend import app as app_module
from backend import token as aig_token
from backend.models import OptimizeRequest, OptimizeResponse, TestPromptRequest, TestPromptResponse
from backend.optimizer.pipeline import optimize

router = APIRouter()


def _upstream_error_detail(err_j: object) -> str:
    if not isinstance(err_j, dict) or "error" not in err_j:
        return str(err_j)
    e = err_j["error"]
    if isinstance(e, str):
        return e
    if isinstance(e, dict) and e.get("message") is not None:
        m = e["message"]
        t = e.get("type", "")
        return f"{m} ({t})" if t else str(m)
    return str(e)


def _extract_message_text(message: object) -> str | None:
    if not isinstance(message, dict):
        return None
    c = message.get("content")
    if c is None:
        return None
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        parts: list[str] = []
        for p in c:
            if isinstance(p, dict) and p.get("type") == "text" and p.get("text") is not None:
                parts.append(str(p["text"]))
            elif isinstance(p, str):
                parts.append(p)
        return "".join(parts) if parts else None
    return str(c)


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


@router.post("/test-prompt", response_model=TestPromptResponse)
async def test_prompt(req: TestPromptRequest):
    if not aig_token.account_id.strip():
        raise HTTPException(
            status_code=503,
            detail="Set CF_ACCOUNT_ID (env) or account_id in backend/token.py for AI Gateway.",
        )
    if not (aig_token.token or "").strip():
        raise HTTPException(
            status_code=503,
            detail="Set CF_AIG_TOKEN (env) or token in backend/token.py — needs Workers AI (and AI Gateway) access.",
        )

    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="text is required")

    model = (req.model or "").strip()
    if not model.startswith("workers-ai/"):
        raise HTTPException(
            status_code=400,
            detail="Only Cloudflare Workers AI models are supported (e.g. workers-ai/@cf/meta/llama-3.1-8b-instruct).",
        )

    base = f"https://gateway.ai.cloudflare.com/v1/{aig_token.account_id.strip()}/{aig_token.gateway_id.strip()}/compat"
    url = f"{base}/chat/completions"

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": text}],
    }

    # Cloudflare only: one API token with Workers AI (e.g. Workers AI Read).
    # See https://developers.cloudflare.com/ai-gateway/usage/providers/workersai/ (OpenAI-compatible compat)
    t = aig_token.token.strip()
    headers: dict[str, str] = {
        "Authorization": f"Bearer {t}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            r = await client.post(
                url,
                headers=headers,
                json=payload,
            )
    except httpx.RequestError as e:
        raise HTTPException(status_code=502, detail=f"AI Gateway request failed: {e}") from e

    if r.status_code >= 400:
        try:
            err_j = r.json()
            detail = _upstream_error_detail(err_j)
        except Exception:
            detail = r.text or r.reason_phrase
        raise HTTPException(status_code=502, detail=detail)

    try:
        data = r.json()
    except Exception:
        raise HTTPException(status_code=502, detail="Invalid JSON from AI Gateway")

    choices = data.get("choices")
    if not choices:
        raise HTTPException(status_code=502, detail="No choices in AI Gateway response")

    msg = choices[0].get("message") or {}
    text = _extract_message_text(msg if isinstance(msg, dict) else {})
    if not text:
        raise HTTPException(status_code=502, detail="No message content in response")

    return TestPromptResponse(content=text, model=req.model)

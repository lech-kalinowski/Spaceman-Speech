from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend import config


# ---------------------------------------------------------------------------
# Global model singletons (loaded once at startup)
# ---------------------------------------------------------------------------
nlp = None
embed_model = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global nlp, embed_model

    # Load spaCy
    try:
        import spacy
        nlp = spacy.load(config.SPACY_MODEL)
        print(f"[+] spaCy model '{config.SPACY_MODEL}' loaded")
    except Exception as e:
        print(f"[!] spaCy not available, falling back to regex-only strategies: {e}")

    # Load sentence-transformers
    try:
        from sentence_transformers import SentenceTransformer
        embed_model = SentenceTransformer(config.SENTENCE_MODEL)
        print(f"[+] Sentence model '{config.SENTENCE_MODEL}' loaded")
    except Exception as e:
        print(f"[!] sentence-transformers not available, similarity scoring disabled: {e}")

    yield


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(title="Spaceman Speech", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Import routes after app is created
from backend.routes import router  # noqa: E402
app.include_router(router, prefix="/api")

# Serve frontend static files (must be last so it doesn't shadow /api)
frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")

"""Optional secure backend proxy for Trading AI Analyst.

The API key stays on the server. The Android application only knows the
backend URL and an optional access token.

Run:
    pip install -r requirements.txt
    set OPENAI_API_KEY=...        (Windows)
    uvicorn main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import base64
import os
import secrets
import time
from collections import defaultdict, deque
from typing import Any, Deque, Dict, List

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

APP_NAME = "Trading AI Analyst Backend"
MAX_IMAGE_BYTES = 12 * 1024 * 1024
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}
RATE_LIMIT = 20
RATE_WINDOW = 60

app = FastAPI(title=APP_NAME, version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST", "GET"],
    allow_headers=["Authorization", "Content-Type"],
)

_hits: Dict[str, Deque[float]] = defaultdict(deque)


class AnalyzeRequest(BaseModel):
    pair: str = Field(min_length=3, max_length=20)
    timeframe: str = Field(min_length=1, max_length=10)
    pdf_context: str = Field(default="", max_length=20000)
    mime: str = Field(default="image/png", max_length=40)
    image_base64: str = Field(min_length=16)


class ChatRequest(BaseModel):
    messages: List[Dict[str, Any]] = Field(min_length=1, max_length=40)


def _token_check(authorization: str | None) -> None:
    expected = os.environ.get("BACKEND_TOKEN", "").strip()
    if not expected:
        return
    provided = (authorization or "").replace("Bearer ", "", 1).strip()
    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Jeton backend invalide.")


def _rate_limit(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    now = time.time()
    bucket = _hits[client]
    while bucket and now - bucket[0] > RATE_WINDOW:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Trop de requêtes. Réessayez dans une minute.")
    bucket.append(now)


def _provider_config() -> tuple:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()
    if not api_key:
        raise HTTPException(status_code=503, detail="Service IA non configuré sur le serveur.")
    if not base_url.startswith("https://"):
        raise HTTPException(status_code=500, detail="Le fournisseur IA doit utiliser HTTPS.")
    return api_key, base_url, model


async def _call_provider(messages: List[Dict[str, Any]], max_tokens: int = 2200) -> str:
    api_key, base_url, model = _provider_config()
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": max_tokens,
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Délai dépassé chez le fournisseur IA.") from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Fournisseur IA injoignable.") from exc

    if response.status_code == 401:
        raise HTTPException(status_code=502, detail="Clé du fournisseur IA refusée.")
    if response.status_code == 429:
        raise HTTPException(status_code=429, detail="Quota du fournisseur IA atteint.")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Fournisseur IA en erreur ({response.status_code}).")
    try:
        data = response.json()
        return data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Réponse du fournisseur IA illisible.") from exc


@app.get("/health")
async def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": APP_NAME,
        "provider_configured": bool(os.environ.get("OPENAI_API_KEY")),
        "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
    }


@app.post("/analyze")
async def analyze(
    body: AnalyzeRequest,
    request: Request,
    authorization: str | None = Header(default=None),
) -> Dict[str, str]:
    _token_check(authorization)
    _rate_limit(request)
    if body.mime not in ALLOWED_MIME:
        raise HTTPException(status_code=415, detail="Format d'image non autorisé.")
    try:
        raw = base64.b64decode(body.image_base64, validate=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Image base64 invalide.") from exc
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image trop volumineuse.")
    if len(raw) < 16:
        raise HTTPException(status_code=400, detail="Image vide.")

    messages = [
        {
            "role": "system",
            "content": (
                "Tu es TRADING AI ANALYST, analyste Forex professionnel. "
                "N'invente jamais un prix ou un indicateur. Si la capture est illisible, "
                "réponds avec decision=NO_TRADE et needs_more_info=true. "
                "Réponds uniquement en JSON valide avec les champs : instrument, timeframe, "
                "direction, decision, confidence, confidence_limits, needs_more_info, "
                "missing_info, entry_zone, stop_loss, take_profits, risk_reward, "
                "recommended_risk_pct, support_levels, resistance_levels, market_structure, "
                "patterns, indicators_visible, liquidity_zones, entry_conditions, "
                "invalidation_conditions, reasons, risks, explanation, sources."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Instrument : {body.pair}\nUnité de temps : {body.timeframe}\n"
                + (f"Extraits PDF (source B) :\n{body.pdf_context}\n" if body.pdf_context else "")
                + "Analyse la capture. Distingue source A (général), B (PDF) et C (capture)."
            ),
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "Capture à analyser."},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{body.mime};base64,{body.image_base64}"},
                },
            ],
        },
    ]
    content = await _call_provider(messages)
    return {"content": content}


@app.post("/chat")
async def chat(
    body: ChatRequest,
    request: Request,
    authorization: str | None = Header(default=None),
) -> Dict[str, str]:
    _token_check(authorization)
    _rate_limit(request)
    allowed = {"system", "user", "assistant"}
    for message in body.messages:
        if message.get("role") not in allowed or not isinstance(message.get("content"), (str, list)):
            raise HTTPException(status_code=400, detail="Message invalide.")
    content = await _call_provider(body.messages, max_tokens=1200)
    return {"content": content}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))

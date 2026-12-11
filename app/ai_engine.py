"""AI engine: OpenAI-compatible vision analysis and conversational assistant.

Two modes:
- direct: the user's API key is stored locally in the private app folder.
- backend: the key stays on the server; the app only knows the backend URL.
"""
from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import requests

from .analysis import build_analysis_messages, build_chat_messages
from .security import SecurityError, assert_https_url, validate_image


class AIError(RuntimeError):
    """User-facing AI error with a French message."""


@dataclass
class AIConfig:
    mode: str = "direct"
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    api_key: str = ""
    backend_url: str = ""
    backend_token: str = ""
    timeout: int = 90


def _is_local(url: str) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return False
    return host in {"localhost", "127.0.0.1", "10.0.2.2"}


def _endpoint(base_url: str, suffix: str) -> str:
    base = (base_url or "").strip().rstrip("/")
    return base + suffix


def _post(url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: int) -> Dict[str, Any]:
    safe_url = assert_https_url(url, allow_localhost=True)
    try:
        response = requests.post(
            safe_url,
            headers=headers,
            json=payload,
            timeout=(15, max(20, timeout)),
        )
    except requests.Timeout as exc:
        raise AIError(
            "Délai dépassé : le service d'IA n'a pas répondu. Vérifiez votre connexion et réessayez."
        ) from exc
    except requests.ConnectionError as exc:
        raise AIError(
            "Impossible de joindre le service d'IA. Vérifiez votre connexion Internet et l'URL configurée."
        ) from exc
    except requests.RequestException as exc:
        raise AIError(f"Erreur réseau : {exc.__class__.__name__}") from exc

    if response.status_code == 401:
        raise AIError("Clé API invalide ou expirée (401). Vérifiez la configuration.")
    if response.status_code == 403:
        raise AIError("Accès refusé par le service d'IA (403). Vérifiez les permissions de votre clé.")
    if response.status_code == 404:
        raise AIError("URL ou modèle introuvable (404). Vérifiez l'URL de base et le nom du modèle.")
    if response.status_code == 429:
        raise AIError("Quota ou limite de débit atteint (429). Réessayez plus tard.")
    if response.status_code >= 500:
        raise AIError(f"Le service d'IA est indisponible ({response.status_code}). Réessayez plus tard.")
    if response.status_code >= 400:
        detail = ""
        try:
            body = response.json()
            detail = str(body.get("error", {}).get("message") or body.get("message") or "")
        except ValueError:
            detail = response.text[:200]
        raise AIError(f"Requête refusée par le service d'IA ({response.status_code}). {detail}".strip())

    try:
        data = response.json()
    except ValueError as exc:
        raise AIError("Réponse non JSON du service d'IA.") from exc
    if not isinstance(data, dict):
        raise AIError("Réponse inattendue du service d'IA.")
    return data


def _extract_content(data: Dict[str, Any]) -> str:
    if "content" in data and isinstance(data["content"], str):
        return data["content"]
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise AIError("Le service d'IA n'a renvoyé aucun contenu exploitable.")
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        if parts:
            return "\n".join(parts)
    raise AIError("Format de réponse de l'IA non reconnu.")


def _direct_headers(config: AIConfig) -> Dict[str, str]:
    if not config.api_key.strip():
        raise AIError("Aucune clé API configurée. Ouvrez Paramètres → Clé API.")
    return {
        "Authorization": f"Bearer {config.api_key.strip()}",
        "Content-Type": "application/json",
        "User-Agent": "TradingAIAnalyst/1.0",
    }


def _backend_headers(config: AIConfig) -> Dict[str, str]:
    headers = {"Content-Type": "application/json", "User-Agent": "TradingAIAnalyst/1.0"}
    if config.backend_token.strip():
        headers["Authorization"] = f"Bearer {config.backend_token.strip()}"
    return headers


def analyze_chart(
    config: AIConfig,
    image_path: str,
    pair: str,
    timeframe: str,
    pdf_context: str = "",
) -> str:
    mime = validate_image(image_path)
    with open(image_path, "rb") as handle:
        encoded = base64.b64encode(handle.read()).decode("ascii")

    if config.mode == "backend":
        if not config.backend_url.strip():
            raise AIError("Mode backend sélectionné mais aucune URL de backend configurée.")
        payload = {
            "pair": pair,
            "timeframe": timeframe,
            "pdf_context": pdf_context,
            "mime": mime,
            "image_base64": encoded,
        }
        data = _post(
            _endpoint(config.backend_url, "/analyze"),
            _backend_headers(config),
            payload,
            config.timeout,
        )
        return _extract_content(data)

    messages = build_analysis_messages(pair, timeframe, pdf_context)
    messages.append(
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "Voici la capture d'écran à analyser."},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{encoded}"},
                },
            ],
        }
    )
    payload: Dict[str, Any] = {
        "model": config.model.strip() or "gpt-4o-mini",
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 2200,
        "response_format": {"type": "json_object"},
    }
    url = _endpoint(config.base_url, "/chat/completions")
    headers = _direct_headers(config)
    try:
        data = _post(url, headers, payload, config.timeout)
    except AIError as exc:
        if "400" not in str(exc):
            raise
        payload.pop("response_format", None)
        data = _post(url, headers, payload, config.timeout)
    return _extract_content(data)


def chat(
    config: AIConfig,
    history: List[Dict[str, str]],
    question: str,
    analysis_context: str = "",
    pdf_context: str = "",
) -> str:
    messages = build_chat_messages(history, question, analysis_context, pdf_context)

    if config.mode == "backend":
        if not config.backend_url.strip():
            raise AIError("Mode backend sélectionné mais aucune URL de backend configurée.")
        data = _post(
            _endpoint(config.backend_url, "/chat"),
            _backend_headers(config),
            {"messages": messages},
            config.timeout,
        )
        return _extract_content(data)

    payload = {
        "model": config.model.strip() or "gpt-4o-mini",
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 1200,
    }
    data = _post(
        _endpoint(config.base_url, "/chat/completions"),
        _direct_headers(config),
        payload,
        config.timeout,
    )
    return _extract_content(data)


def test_connection(config: AIConfig) -> str:
    if config.mode == "backend":
        if not config.backend_url.strip():
            raise AIError("Aucune URL de backend configurée.")
        url = _endpoint(config.backend_url, "/health")
        safe_url = assert_https_url(url, allow_localhost=True)
        try:
            response = requests.get(url=safe_url, headers=_backend_headers(config), timeout=20)
        except requests.RequestException as exc:
            raise AIError(f"Backend injoignable : {exc.__class__.__name__}") from exc
        if response.status_code != 200:
            raise AIError(f"Backend en erreur (HTTP {response.status_code}).")
        return "Backend joignable."

    if not config.api_key.strip():
        raise AIError("Aucune clé API configurée.")
    url = _endpoint(config.base_url, "/models")
    safe_url = assert_https_url(url, allow_localhost=True)
    try:
        response = requests.get(url=safe_url, headers=_direct_headers(config), timeout=20)
    except requests.RequestException as exc:
        raise AIError(f"Service d'IA injoignable : {exc.__class__.__name__}") from exc
    if response.status_code == 200:
        return "Connexion au service d'IA réussie."
    if response.status_code == 401:
        raise AIError("Clé API refusée (401).")
    raise AIError(f"Le service a répondu HTTP {response.status_code}.")

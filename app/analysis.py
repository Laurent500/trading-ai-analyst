"""Structured AI analysis schema, validation and French formatting."""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

DECISIONS = {"BUY", "SELL", "WAIT", "NO_TRADE"}
DIRECTIONS = {"BULLISH", "BEARISH", "SIDEWAYS", "UNKNOWN"}
PAIRS = ["EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "USD/CHF", "USD/CAD", "XAU/USD"]
TIMEFRAMES = ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"]


class AnalysisError(ValueError):
    """Raised when the AI answer cannot be parsed or validated."""


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    if isinstance(value, str):
        if not value.strip():
            return []
        return [value.strip()]
    return [value]


def _as_str_list(value: Any) -> List[str]:
    return [str(item).strip() for item in _as_list(value) if str(item).strip()]


def _as_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = str(value).strip().replace(",", ".").replace("%", "").replace(" ", "")
        text = re.sub(r"[^0-9eE+\-.]", "", text)
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
    if not math.isfinite(number):
        return None
    return number


def _midpoint(low: Optional[float], high: Optional[float]) -> Optional[float]:
    if low is not None and high is not None:
        return (low + high) / 2.0
    return low if low is not None else high


@dataclass
class AnalysisResult:
    pair: str
    timeframe: str
    direction: str = "UNKNOWN"
    decision: str = "NO_TRADE"
    confidence: int = 0
    confidence_limits: List[str] = field(default_factory=list)
    needs_more_info: bool = False
    missing_info: List[str] = field(default_factory=list)
    entry_low: Optional[float] = None
    entry_high: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profits: List[float] = field(default_factory=list)
    risk_reward: Optional[float] = None
    recommended_risk_pct: Optional[float] = None
    support_levels: List[float] = field(default_factory=list)
    resistance_levels: List[float] = field(default_factory=list)
    market_structure: str = ""
    patterns: List[str] = field(default_factory=list)
    indicators_visible: Dict[str, Any] = field(default_factory=dict)
    liquidity_zones: List[str] = field(default_factory=list)
    entry_conditions: List[str] = field(default_factory=list)
    invalidation_conditions: List[str] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    explanation: str = ""
    sources: Dict[str, List[str]] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def entry_mid(self) -> Optional[float]:
        return _midpoint(self.entry_low, self.entry_high)

    @property
    def tp1(self) -> Optional[float]:
        return self.take_profits[0] if self.take_profits else None

    @property
    def tp2(self) -> Optional[float]:
        return self.take_profits[1] if len(self.take_profits) > 1 else None

    @property
    def tp3(self) -> Optional[float]:
        return self.take_profits[2] if len(self.take_profits) > 2 else None

    def to_record(self, image_path: str = "") -> Dict[str, Any]:
        return {
            "pair": self.pair,
            "timeframe": self.timeframe,
            "image_path": image_path,
            "decision": self.decision,
            "direction": self.direction,
            "confidence": self.confidence,
            "entry_low": self.entry_low,
            "entry_high": self.entry_high,
            "stop_loss": self.stop_loss,
            "tp1": self.tp1,
            "tp2": self.tp2,
            "tp3": self.tp3,
            "risk_reward": self.risk_reward,
            "risk_pct": self.recommended_risk_pct,
            "explanation": self.explanation,
            "payload": self.raw,
        }


def extract_json(text: str) -> Dict[str, Any]:
    if not text or not text.strip():
        raise AnalysisError("La réponse de l'IA est vide.")
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise AnalysisError("La réponse de l'IA ne contient pas d'objet JSON exploitable.")
    candidate = cleaned[start : end + 1]
    try:
        data = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise AnalysisError(f"JSON invalide dans la réponse de l'IA : {exc}") from exc
    if not isinstance(data, dict):
        raise AnalysisError("La réponse de l'IA n'est pas un objet JSON.")
    return data


def parse_analysis(data: Dict[str, Any], pair: str = "", timeframe: str = "") -> AnalysisResult:
    if not isinstance(data, dict):
        raise AnalysisError("Structure d'analyse invalide.")

    decision = str(data.get("decision", "NO_TRADE")).strip().upper().replace(" ", "_")
    aliases = {
        "BUY": "BUY",
        "ACHAT": "BUY",
        "SELL": "SELL",
        "VENTE": "SELL",
        "WAIT": "WAIT",
        "ATTENDRE": "WAIT",
        "NO_TRADE": "NO_TRADE",
        "NOTRADE": "NO_TRADE",
        "PAS_DE_TRADE": "NO_TRADE",
    }
    decision = aliases.get(decision, "NO_TRADE")

    direction = str(data.get("direction", "UNKNOWN")).strip().upper()
    if direction in {"HAUSSIER", "HAUSSIERE", "BULL"}:
        direction = "BULLISH"
    elif direction in {"BAISSIER", "BAISSIERE", "BEAR"}:
        direction = "BEARISH"
    elif direction in {"RANGE", "LATERAL", "NEUTRE"}:
        direction = "SIDEWAYS"
    if direction not in DIRECTIONS:
        direction = "UNKNOWN"

    entry_zone = data.get("entry_zone") or {}
    if not isinstance(entry_zone, dict):
        entry_zone = {}
    entry_low = _as_float(entry_zone.get("low", data.get("entry_low")))
    entry_high = _as_float(entry_zone.get("high", data.get("entry_high")))
    if entry_low is not None and entry_high is not None and entry_low > entry_high:
        entry_low, entry_high = entry_high, entry_low

    take_profits = []
    for item in _as_list(data.get("take_profits")):
        value = _as_float(item)
        if value is not None:
            take_profits.append(value)
    if not take_profits:
        for key in ("tp1", "take_profit_1", "take_profit1"):
            value = _as_float(data.get(key))
            if value is not None:
                take_profits.append(value)
                break

    support_levels = [v for v in (_as_float(i) for i in _as_list(data.get("support_levels"))) if v is not None]
    resistance_levels = [v for v in (_as_float(i) for i in _as_list(data.get("resistance_levels"))) if v is not None]

    sources_raw = data.get("sources") or {}
    sources: Dict[str, List[str]] = {}
    if isinstance(sources_raw, dict):
        for key in ("screenshot", "general_knowledge", "pdf_knowledge"):
            sources[key] = _as_str_list(sources_raw.get(key))
    elif isinstance(sources_raw, list):
        sources["screenshot"] = _as_str_list(sources_raw)

    confidence = _as_float(data.get("confidence")) or 0.0
    confidence_int = max(0, min(100, int(round(confidence))))

    result = AnalysisResult(
        pair=pair or str(data.get("instrument") or data.get("pair") or ""),
        timeframe=timeframe or str(data.get("timeframe") or ""),
        direction=direction,
        decision=decision,
        confidence=confidence_int,
        confidence_limits=_as_str_list(data.get("confidence_limits")),
        needs_more_info=bool(data.get("needs_more_info")),
        missing_info=_as_str_list(data.get("missing_info")),
        entry_low=entry_low,
        entry_high=entry_high,
        stop_loss=_as_float(data.get("stop_loss")),
        take_profits=take_profits[:3],
        risk_reward=_as_float(data.get("risk_reward")),
        recommended_risk_pct=_as_float(data.get("recommended_risk_pct")),
        support_levels=support_levels,
        resistance_levels=resistance_levels,
        market_structure=str(data.get("market_structure") or "").strip(),
        patterns=_as_str_list(data.get("patterns")),
        indicators_visible=(
            data.get("indicators_visible")
            if isinstance(data.get("indicators_visible"), dict)
            else {}
        ),
        liquidity_zones=_as_str_list(data.get("liquidity_zones")),
        entry_conditions=_as_str_list(data.get("entry_conditions")),
        invalidation_conditions=_as_str_list(data.get("invalidation_conditions")),
        reasons=_as_str_list(data.get("reasons")),
        risks=_as_str_list(data.get("risks")),
        explanation=str(data.get("explanation") or "").strip(),
        sources=sources,
        raw=data,
    )
    validate_analysis(result)
    return result


def validate_analysis(result: AnalysisResult) -> AnalysisResult:
    """Apply deterministic safety rules: never present an unsupported signal."""
    warnings: List[str] = []

    if result.needs_more_info or result.missing_info:
        if result.decision in {"BUY", "SELL"}:
            warnings.append("Le signal a été rétrogradé : des informations essentielles manquent.")
        result.decision = "NO_TRADE"
        if not result.missing_info:
            result.missing_info.append(
                "Capture plus lisible avec les prix, l'unité de temps et les indicateurs visibles."
            )

    if result.decision in {"BUY", "SELL"}:
        entry = result.entry_mid
        missing = []
        if entry is None:
            missing.append("zone d'entrée")
        if result.stop_loss is None:
            missing.append("Stop Loss")
        if not result.take_profits:
            missing.append("Take Profit")
        if missing:
            warnings.append(
                "Décision rétrogradée en WAIT : prix manquants (" + ", ".join(missing) + ")."
            )
            result.decision = "WAIT"
        else:
            first_tp = result.take_profits[0]
            if result.decision == "BUY":
                if not (first_tp > entry > result.stop_loss):
                    warnings.append(
                        "Incohérence des prix pour un BUY : TP1 doit être au-dessus de l'entrée "
                        "et le Stop Loss en dessous."
                    )
                    result.decision = "WAIT"
            else:
                if not (first_tp < entry < result.stop_loss):
                    warnings.append(
                        "Incohérence des prix pour un SELL : TP1 doit être en-dessous de l'entrée "
                        "et le Stop Loss au-dessus."
                    )
                    result.decision = "WAIT"

            if result.decision in {"BUY", "SELL"}:
                sl_distance = abs(entry - result.stop_loss)
                if sl_distance <= 1e-12:
                    warnings.append("Stop Loss confondu avec l'entrée : trade invalide.")
                    result.decision = "WAIT"

    entry = result.entry_mid
    if entry is not None and result.stop_loss is not None and result.take_profits:
        distance = abs(entry - result.stop_loss)
        if distance > 0:
            computed_rr = abs(result.take_profits[0] - entry) / distance
            if result.risk_reward is None:
                result.risk_reward = round(computed_rr, 2)
            elif abs(result.risk_reward - computed_rr) > max(0.3, computed_rr * 0.35):
                warnings.append(
                    f"R:R annoncé ({result.risk_reward}) différent du calcul "
                    f"({computed_rr:.2f}) : le calcul déterministe est retenu."
                )
                result.risk_reward = round(computed_rr, 2)

    if result.recommended_risk_pct is not None:
        if result.recommended_risk_pct <= 0:
            warnings.append("Risque recommandé invalide : valeur ignorée.")
            result.recommended_risk_pct = None
        elif result.recommended_risk_pct > 2.0:
            warnings.append(
                "Risque recommandé supérieur à 2 % : niveau agressif, déconseillé aux débutants."
            )

    if result.decision in {"BUY", "SELL"} and result.confidence < 40:
        warnings.append(
            "Confiance faible (< 40 %) : le setup ne doit pas être traité comme une confirmation."
        )

    if result.decision == "BUY" or result.decision == "SELL":
        if not result.invalidation_conditions:
            warnings.append("Aucune condition d'invalidation fournie : setup incomplet.")
            result.decision = "WAIT"
        if not result.entry_conditions:
            warnings.append("Aucune condition d'entrée fournie : setup incomplet.")
            result.decision = "WAIT"

    if not result.confidence_limits:
        result.confidence_limits.append(
            "Analyse basée uniquement sur la capture fournie ; les données de marché en temps réel "
            "ne sont pas vérifiées."
        )

    result.warnings = warnings
    return result


def format_result_fr(result: AnalysisResult) -> str:
    def fmt_price(value: Optional[float]) -> str:
        if value is None:
            return "non lisible"
        return f"{value:.5f}".rstrip("0").rstrip(".")

    def fmt_list(values: List[Any], empty: str = "non identifié") -> str:
        if not values:
            return empty
        return ", ".join(str(v) for v in values)

    lines: List[str] = []
    lines.append(f"Paire : {result.pair or 'non précisée'}")
    lines.append(f"Unité de temps : {result.timeframe or 'non précisée'}")
    lines.append(f"Direction du marché : {result.direction}")
    lines.append(f"Décision : {result.decision}")
    lines.append(f"Confiance : {result.confidence} %")

    if result.needs_more_info or result.missing_info:
        lines.append("")
        lines.append("Informations manquantes :")
        for item in result.missing_info:
            lines.append(f"- {item}")

    if result.entry_mid is not None:
        if result.entry_low is not None and result.entry_high is not None and result.entry_low != result.entry_high:
            lines.append(f"Zone d'entrée : {fmt_price(result.entry_low)} – {fmt_price(result.entry_high)}")
        else:
            lines.append(f"Entrée : {fmt_price(result.entry_mid)}")
    else:
        lines.append("Entrée : non lisible")

    lines.append(f"Stop Loss : {fmt_price(result.stop_loss)}")
    if result.take_profits:
        for index, tp in enumerate(result.take_profits, start=1):
            lines.append(f"Take Profit {index} : {fmt_price(tp)}")
    else:
        lines.append("Take Profits : non lisibles")

    lines.append(f"Ratio Risque/Rendement : {result.risk_reward if result.risk_reward is not None else 'non calculé'}")
    if result.recommended_risk_pct is not None:
        lines.append(f"Risque recommandé : {result.recommended_risk_pct:.2f} %")

    lines.append("")
    lines.append("Niveaux clés :")
    lines.append(f"Supports : {fmt_list(result.support_levels)}")
    lines.append(f"Résistances : {fmt_list(result.resistance_levels)}")

    if result.market_structure:
        lines.append("")
        lines.append("Structure du marché :")
        lines.append(result.market_structure)

    if result.patterns:
        lines.append("")
        lines.append("Figures et price action :")
        lines.append(fmt_list(result.patterns))

    if result.indicators_visible:
        lines.append("")
        lines.append("Indicateurs visibles :")
        for key, value in result.indicators_visible.items():
            lines.append(f"- {key} : {value}")

    if result.liquidity_zones:
        lines.append("")
        lines.append("Zones de liquidité potentielles :")
        lines.append(fmt_list(result.liquidity_zones))

    if result.entry_conditions:
        lines.append("")
        lines.append("Conditions d'entrée :")
        for item in result.entry_conditions:
            lines.append(f"- {item}")

    if result.invalidation_conditions:
        lines.append("")
        lines.append("Conditions d'invalidation :")
        for item in result.invalidation_conditions:
            lines.append(f"- {item}")

    if result.reasons:
        lines.append("")
        lines.append("Raisons du scénario :")
        for item in result.reasons:
            lines.append(f"- {item}")

    if result.risks:
        lines.append("")
        lines.append("Risques et incertitudes :")
        for item in result.risks:
            lines.append(f"- {item}")

    if result.explanation:
        lines.append("")
        lines.append("Explication détaillée :")
        lines.append(result.explanation)

    lines.append("")
    lines.append("Sources :")
    lines.append("A. Connaissances générales : " + (fmt_list(result.sources.get("general_knowledge", []), "aucune")))
    lines.append("B. PDF utilisateur : " + (fmt_list(result.sources.get("pdf_knowledge", []), "aucune")))
    lines.append("C. Analyse de la capture : " + (fmt_list(result.sources.get("screenshot", []), "aucune")))

    if result.confidence_limits:
        lines.append("")
        lines.append("Limites de l'analyse :")
        for item in result.confidence_limits:
            lines.append(f"- {item}")

    if result.warnings:
        lines.append("")
        lines.append("Avertissements automatiques :")
        for item in result.warnings:
            lines.append(f"- {item}")

    lines.append("")
    lines.append(
        "Aucun ordre n'est exécuté. Cette analyse est une aide à la décision, "
        "pas une garantie de résultat."
    )
    return "\n".join(lines)


SYSTEM_PROMPT = """Tu es TRADING AI ANALYST, analyste technique Forex professionnel, discipliné et honnête.

RÈGLES ABSOLUES :
1. Tu ne donnes JAMAIS d'ordre automatique et tu ne prétends jamais pouvoir trader à la place de l'utilisateur.
2. Tu n'inventes JAMAIS un prix, un niveau, une valeur d'indicateur ou une figure qui n'est pas visible sur la capture.
3. Si un prix est illisible ou absent, tu l'indiques dans "missing_info" et tu demandes une capture plus claire.
4. Tu ne confonds jamais un scénario possible avec un signal confirmé.
5. Tu distingues toujours tes sources :
   A. connaissances générales de trading ;
   B. informations extraites des PDF fournis par l'utilisateur ;
   C. analyse de la capture d'écran.
6. Tu fournis toujours les conditions d'invalidation du scénario.
7. Tu ne promets aucun profit et tu rappelles les limites de l'analyse.

MÉTHODE D'ANALYSE (dans cet ordre) :
1. Identifier l'instrument et l'unité de temps si visibles.
2. Déterminer la structure : sommets/creux plus hauts ou plus bas.
3. Identifier supports, résistances et zones de liquidité.
4. Analyser les figures de chandeliers et le price action.
5. Détecter breakout, retest, fausse cassure.
6. Examiner uniquement les indicateurs visibles (EMA 20/50/200, RSI, MACD, Bollinger).
7. Comparer avec les stratégies des PDF si un contexte PDF est fourni.
8. Décider : BUY, SELL, WAIT ou NO_TRADE.

Tu réponds UNIQUEMENT avec un objet JSON valide, sans texte avant ou après, au format :
{
  "instrument": "EUR/USD",
  "timeframe": "H1",
  "direction": "BULLISH|BEARISH|SIDEWAYS|UNKNOWN",
  "decision": "BUY|SELL|WAIT|NO_TRADE",
  "confidence": 0,
  "confidence_limits": ["..."],
  "needs_more_info": false,
  "missing_info": [],
  "entry_zone": {"low": null, "high": null},
  "stop_loss": null,
  "take_profits": [],
  "risk_reward": null,
  "recommended_risk_pct": null,
  "support_levels": [],
  "resistance_levels": [],
  "market_structure": "",
  "patterns": [],
  "indicators_visible": {},
  "liquidity_zones": [],
  "entry_conditions": [],
  "invalidation_conditions": [],
  "reasons": [],
  "risks": [],
  "explanation": "",
  "sources": {"screenshot": [], "general_knowledge": [], "pdf_knowledge": []}
}

Rappels : les prix doivent être des nombres, pas des chaînes. Si un indicateur n'est pas visible, ne l'inclus pas. Si la capture ne permet pas une analyse fiable, utilise "NO_TRADE" et "needs_more_info": true.
"""


def build_analysis_messages(pair: str, timeframe: str, pdf_context: str = "") -> List[Dict[str, str]]:
    user_parts = [
        f"Instrument sélectionné : {pair}",
        f"Unité de temps sélectionnée : {timeframe}",
        "Analyse la capture d'écran fournie selon la méthode imposée.",
    ]
    if pdf_context:
        user_parts.append(
            "SOURCE B — Extraits de PDF utilisateur (à citer si utilisés) :\n" + pdf_context
        )
    else:
        user_parts.append("Aucun PDF utilisateur fourni pour cette analyse.")
    user_parts.append(
        "Si des prix exacts ne sont pas lisibles, ne les invente pas : mets needs_more_info=true "
        "et décris précisément ce qui manque."
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n\n".join(user_parts)},
    ]


CHAT_SYSTEM_PROMPT = """Tu es l'assistant pédagogique de TRADING AI ANALYST.
Tu expliques en français simple, et en malgache si l'utilisateur le demande.
Tu ne donnes pas d'ordre de trading et tu ne promets aucun profit.
Tu distingues clairement :
A. les connaissances générales,
B. les informations issues des PDF de l'utilisateur,
C. l'analyse de la capture.
Si une information n'est pas disponible, tu le dis au lieu de l'inventer.
Réponds de façon structurée et concise.
"""


def build_chat_messages(
    history: List[Dict[str, str]],
    question: str,
    analysis_context: str = "",
    pdf_context: str = "",
) -> List[Dict[str, str]]:
    messages: List[Dict[str, str]] = [{"role": "system", "content": CHAT_SYSTEM_PROMPT}]
    if analysis_context:
        messages.append(
            {
                "role": "system",
                "content": "SOURCE C — Dernière analyse enregistrée :\n" + analysis_context,
            }
        )
    if pdf_context:
        messages.append(
            {
                "role": "system",
                "content": "SOURCE B — Extraits de PDF utilisateur :\n" + pdf_context,
            }
        )
    for item in history[-8:]:
        role = item.get("role")
        content = item.get("content")
        if role in {"user", "assistant"} and content:
            messages.append({"role": role, "content": str(content)})
    messages.append({"role": "user", "content": question})
    return messages

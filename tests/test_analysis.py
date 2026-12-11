import json

import pytest

from app.analysis import (
    AnalysisError,
    extract_json,
    format_result_fr,
    parse_analysis,
    validate_analysis,
)


def sample_payload():
    return {
        "instrument": "EUR/USD",
        "timeframe": "H1",
        "direction": "BULLISH",
        "decision": "BUY",
        "confidence": 72,
        "confidence_limits": ["Pas de données tick par tick"],
        "needs_more_info": False,
        "missing_info": [],
        "entry_zone": {"low": 1.0850, "high": 1.0860},
        "stop_loss": 1.0820,
        "take_profits": [1.0900, 1.0930, 1.0960],
        "risk_reward": 2.0,
        "recommended_risk_pct": 0.5,
        "support_levels": [1.0800],
        "resistance_levels": [1.0900],
        "market_structure": "Sommets et creux ascendants",
        "patterns": ["Engulfing haussier"],
        "indicators_visible": {"EMA 20": "au-dessus de l'EMA 50"},
        "liquidity_zones": ["Sous 1.0800"],
        "entry_conditions": ["Clôture au-dessus de 1.0860"],
        "invalidation_conditions": ["Clôture sous 1.0820"],
        "reasons": ["Tendance haussière", "Retest réussi"],
        "risks": ["Volatilité avant news"],
        "explanation": "Le prix respecte la structure haussière.",
        "sources": {
            "screenshot": ["Structure visible"],
            "general_knowledge": ["Gestion du risque"],
            "pdf_knowledge": ["Stratégie breakout-retest"],
        },
    }


def test_valid_buy_is_parsed():
    result = parse_analysis(sample_payload(), "EUR/USD", "H1")
    assert result.decision == "BUY"
    assert result.direction == "BULLISH"
    assert result.tp1 == 1.0900
    assert result.risk_reward == pytest.approx(0.0045 / 0.0035, abs=0.01)


def test_missing_stop_loss_downgrades_to_wait():
    payload = sample_payload()
    payload["stop_loss"] = None
    result = parse_analysis(payload, "EUR/USD", "H1")
    assert result.decision == "WAIT"
    assert any("Stop Loss" in warning for warning in result.warnings)


def test_needs_more_info_forces_no_trade():
    payload = sample_payload()
    payload["needs_more_info"] = True
    payload["missing_info"] = ["Prix illisibles"]
    result = parse_analysis(payload, "EUR/USD", "H1")
    assert result.decision == "NO_TRADE"


def test_incoherent_prices_downgrade():
    payload = sample_payload()
    payload["decision"] = "BUY"
    payload["stop_loss"] = 1.0900  # above entry
    result = parse_analysis(payload, "EUR/USD", "H1")
    assert result.decision == "WAIT"
    assert any("Incohérence" in warning for warning in result.warnings)


def test_confidence_is_clamped():
    payload = sample_payload()
    payload["confidence"] = 150
    result = parse_analysis(payload, "EUR/USD", "H1")
    assert result.confidence == 100


def test_missing_entry_conditions_downgrade():
    payload = sample_payload()
    payload["entry_conditions"] = []
    result = parse_analysis(payload, "EUR/USD", "H1")
    assert result.decision == "WAIT"


def test_extract_json_from_code_fence():
    payload = sample_payload()
    raw = "```json\n" + json.dumps(payload) + "\n```"
    data = extract_json(raw)
    assert data["decision"] == "BUY"


def test_extract_json_invalid():
    with pytest.raises(AnalysisError):
        extract_json("pas de json ici")


def test_format_contains_sources_and_disclaimer():
    result = parse_analysis(sample_payload(), "EUR/USD", "H1")
    text = format_result_fr(result)
    assert "Décision" in text
    assert "Sources" in text
    assert "Aucun ordre n'est exécuté" in text

import math

import pytest

from app.risk import RiskError, RiskInput, calculate_risk, format_risk_fr


def test_eurusd_position_size():
    result = calculate_risk(
        RiskInput(
            balance=1000,
            instrument="EUR/USD",
            entry=1.1000,
            stop_loss=1.0950,
            take_profit=1.1100,
            risk_pct=1.0,
            account_currency="USD",
        )
    )
    assert result.sl_pips == pytest.approx(50.0)
    assert result.pip_value_per_lot == pytest.approx(10.0)
    assert result.lots == pytest.approx(0.02, rel=1e-6)
    assert result.risk_reward == pytest.approx(2.0)
    assert result.potential_loss == pytest.approx(10.0)
    assert result.potential_profit == pytest.approx(20.0)
    assert result.direction == "BUY"


def test_usdjpy_conversion():
    result = calculate_risk(
        RiskInput(
            balance=1000,
            instrument="USD/JPY",
            entry=150.0,
            stop_loss=149.5,
            take_profit=151.0,
            risk_pct=1.0,
            account_currency="USD",
        )
    )
    assert result.sl_pips == pytest.approx(50.0)
    assert result.pip_value_per_lot == pytest.approx(1000 / 150.0)
    expected_lots = 10.0 / (50 * (1000 / 150.0))
    assert result.lots == pytest.approx(expected_lots, rel=1e-6)
    assert result.risk_reward == pytest.approx(2.0)


def test_xauusd_contract():
    result = calculate_risk(
        RiskInput(
            balance=1000,
            instrument="XAU/USD",
            entry=2000.0,
            stop_loss=1990.0,
            take_profit=2020.0,
            risk_pct=1.0,
            account_currency="USD",
        )
    )
    assert result.sl_pips == pytest.approx(1000.0)
    assert result.pip_value_per_lot == pytest.approx(1.0)
    assert result.lots == pytest.approx(0.01, rel=1e-6)
    assert result.contract_size == pytest.approx(100.0)


def test_broker_override_pip_value():
    result = calculate_risk(
        RiskInput(
            balance=1000,
            instrument="EUR/USD",
            entry=1.1000,
            stop_loss=1.0950,
            take_profit=1.1100,
            risk_pct=1.0,
            account_currency="USD",
            pip_value_per_lot=8.0,
        )
    )
    assert result.lots == pytest.approx(10.0 / (50 * 8.0), rel=1e-6)


def test_missing_conversion_rate_is_rejected():
    with pytest.raises(RiskError):
        calculate_risk(
            RiskInput(
                balance=1000,
                instrument="EUR/USD",
                entry=1.1000,
                stop_loss=1.0950,
                take_profit=1.1100,
                risk_pct=1.0,
                account_currency="EUR",
            )
        )


def test_equal_entry_and_stop_is_rejected():
    with pytest.raises(RiskError):
        calculate_risk(
            RiskInput(
                balance=1000,
                instrument="EUR/USD",
                entry=1.1000,
                stop_loss=1.1000,
                take_profit=1.1100,
                risk_pct=1.0,
            )
        )


def test_high_risk_warning():
    result = calculate_risk(
        RiskInput(
            balance=1000,
            instrument="EUR/USD",
            entry=1.1000,
            stop_loss=1.0950,
            take_profit=1.1100,
            risk_pct=3.0,
        )
    )
    assert any("2 %" in warning for warning in result.warnings)


def test_incoherent_stop_direction_warns():
    result = calculate_risk(
        RiskInput(
            balance=1000,
            instrument="EUR/USD",
            entry=1.1000,
            stop_loss=1.1050,
            take_profit=1.1100,
            risk_pct=1.0,
        )
    )
    assert any("BUY" in warning for warning in result.warnings)


def test_format_contains_formulas():
    result = calculate_risk(
        RiskInput(
            balance=1000,
            instrument="EUR/USD",
            entry=1.1000,
            stop_loss=1.0950,
            take_profit=1.1100,
            risk_pct=1.0,
        )
    )
    text = format_risk_fr(result)
    assert "Formules" in text
    assert "Taille de position" in text
    assert "Risque/Rendement" in text


def test_values_are_finite():
    result = calculate_risk(
        RiskInput(
            balance=500,
            instrument="USD/CHF",
            entry=0.9000,
            stop_loss=0.8950,
            take_profit=0.9100,
            risk_pct=0.5,
        )
    )
    assert math.isfinite(result.lots)
    assert result.lots > 0

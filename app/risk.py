"""Deterministic Forex risk management calculator.

No broker connection is used. Contract specifications can differ between
brokers, so the user can override the pip value per lot and the contract size.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional

from .analysis import PAIRS


class RiskError(ValueError):
    """Raised when inputs are missing or inconsistent."""


@dataclass(frozen=True)
class InstrumentSpec:
    symbol: str
    pip_size: float
    contract_size: float
    quote_currency: str
    kind: str = "forex"


INSTRUMENTS = {
    "EUR/USD": InstrumentSpec("EUR/USD", 0.0001, 100_000, "USD"),
    "GBP/USD": InstrumentSpec("GBP/USD", 0.0001, 100_000, "USD"),
    "AUD/USD": InstrumentSpec("AUD/USD", 0.0001, 100_000, "USD"),
    "USD/JPY": InstrumentSpec("USD/JPY", 0.01, 100_000, "JPY"),
    "USD/CHF": InstrumentSpec("USD/CHF", 0.0001, 100_000, "CHF"),
    "USD/CAD": InstrumentSpec("USD/CAD", 0.0001, 100_000, "CAD"),
    # XAU/USD: 1 lot = 100 onces chez la plupart des courtiers.
    # Certains courtiers utilisent 10 onces ou un pip de 0,10 : utilisez l'override.
    "XAU/USD": InstrumentSpec("XAU/USD", 0.01, 100, "USD", kind="metal"),
}

ACCOUNT_CURRENCIES = ["USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD"]

SUPPORTED_INSTRUMENTS = [symbol for symbol in PAIRS if symbol in INSTRUMENTS]


@dataclass
class RiskInput:
    balance: float
    instrument: str
    entry: float
    stop_loss: float
    take_profit: float
    risk_pct: float
    account_currency: str = "USD"
    pip_value_per_lot: Optional[float] = None
    conversion_rate: Optional[float] = None
    contract_size: Optional[float] = None


@dataclass
class RiskResult:
    instrument: str
    direction: str
    account_currency: str
    balance: float
    risk_pct: float
    risk_amount: float
    entry: float
    stop_loss: float
    take_profit: float
    sl_pips: float
    pip_size: float
    pip_value_per_lot: float
    pip_value_source: str
    lots: float
    units: float
    risk_reward: float
    potential_loss: float
    potential_profit: float
    warnings: List[str] = field(default_factory=list)
    formulas: List[str] = field(default_factory=list)
    contract_size: float = 0.0


def _require_positive(value: Optional[float], label: str) -> float:
    if value is None or not math.isfinite(value) or value <= 0:
        raise RiskError(f"{label} doit être un nombre strictement positif.")
    return float(value)


def pip_value_per_lot(
    spec: InstrumentSpec,
    price: float,
    account_currency: str,
    conversion_rate: Optional[float] = None,
    contract_size: Optional[float] = None,
) -> tuple:
    """Return (value in account currency, human readable source)."""
    contract = contract_size if contract_size and contract_size > 0 else spec.contract_size
    value_quote = contract * spec.pip_size
    account = account_currency.upper()
    quote = spec.quote_currency.upper()

    if account == quote:
        return value_quote, f"1 lot = {contract:g} unités ; valeur du pip en {quote} = {value_quote:.6g}"

    if account == "USD" and quote != "USD":
        # Les paires USD/XXX sont cotées en unités de XXX pour 1 USD.
        converted = value_quote / price
        return converted, (
            f"Valeur du pip en {quote} = {value_quote:.6g} ; conversion en USD "
            f"= {value_quote:.6g} / {price:.6g}"
        )

    if quote == "USD" and account != "USD":
        if conversion_rate is None or conversion_rate <= 0:
            raise RiskError(
                f"Taux de conversion USD → {account} requis pour exprimer le risque dans la devise du compte."
            )
        converted = value_quote * conversion_rate
        return converted, (
            f"Valeur du pip en USD = {value_quote:.6g} ; conversion en {account} "
            f"= {value_quote:.6g} × {conversion_rate:.6g}"
        )

    if conversion_rate is None or conversion_rate <= 0:
        raise RiskError(
            f"Taux de conversion {quote} → {account} requis (combien d'unités de {account} "
            f"pour 1 {quote})."
        )
    converted = value_quote * conversion_rate
    return converted, (
        f"Valeur du pip en {quote} = {value_quote:.6g} ; conversion en {account} "
        f"= {value_quote:.6g} × {conversion_rate:.6g}"
    )


def calculate_risk(data: RiskInput) -> RiskResult:
    symbol = (data.instrument or "").strip().upper()
    if symbol not in INSTRUMENTS:
        raise RiskError(
            "Instrument non pris en charge. Choisissez : " + ", ".join(SUPPORTED_INSTRUMENTS)
        )
    spec = INSTRUMENTS[symbol]

    balance = _require_positive(data.balance, "Le solde du compte")
    entry = _require_positive(data.entry, "Le prix d'entrée")
    stop_loss = _require_positive(data.stop_loss, "Le Stop Loss")
    take_profit = _require_positive(data.take_profit, "Le Take Profit")
    risk_pct = _require_positive(data.risk_pct, "Le pourcentage de risque")

    if risk_pct > 100:
        raise RiskError("Le pourcentage de risque ne peut pas dépasser 100 %.")
    if abs(entry - stop_loss) <= 1e-12:
        raise RiskError("Le Stop Loss ne peut pas être égal au prix d'entrée.")

    direction = "BUY" if take_profit > entry else "SELL" if take_profit < entry else "INDETERMINE"
    warnings: List[str] = []

    if direction == "BUY" and stop_loss >= entry:
        warnings.append(
            "Incohérence : pour un BUY, le Stop Loss doit être sous l'entrée. "
            "Vérifiez le sens de votre trade."
        )
    if direction == "SELL" and stop_loss <= entry:
        warnings.append(
            "Incohérence : pour un SELL, le Stop Loss doit être au-dessus de l'entrée. "
            "Vérifiez le sens de votre trade."
        )
    if direction == "INDETERMINE":
        warnings.append("Take Profit égal à l'entrée : le sens du trade ne peut pas être déterminé.")

    if risk_pct > 2.0:
        warnings.append(
            "Risque supérieur à 2 % du compte : niveau agressif. La plupart des professionnels "
            "recommandent 0,5 % à 1 % par trade."
        )
    if risk_pct > 5.0:
        warnings.append("Risque supérieur à 5 % : risque de perte sévère, fortement déconseillé.")

    sl_distance = abs(entry - stop_loss)
    sl_pips = sl_distance / spec.pip_size
    if sl_pips < 1.0:
        warnings.append(
            "Le Stop Loss est inférieur à 1 pip : il sera probablement déclenché par le spread "
            "ou le bruit du marché."
        )

    contract_size = (
        data.contract_size
        if data.contract_size and data.contract_size > 0
        else spec.contract_size
    )
    contract_size = float(contract_size)

    if data.pip_value_per_lot is not None and data.pip_value_per_lot > 0:
        pip_value = float(data.pip_value_per_lot)
        source = "valeur fournie manuellement (spécification du courtier)"
    else:
        pip_value, source = pip_value_per_lot(
            spec,
            entry,
            data.account_currency,
            conversion_rate=data.conversion_rate,
            contract_size=contract_size,
        )

    risk_amount = balance * risk_pct / 100.0
    denominator = sl_pips * pip_value
    if denominator <= 0:
        raise RiskError("Impossible de calculer la taille de position (valeur de pip nulle).")
    lots = risk_amount / denominator
    units = lots * contract_size

    if lots < 0.01:
        warnings.append(
            "Taille de position inférieure à 0,01 lot : certains courtiers imposent un minimum "
            "de 0,01 lot. Arrondissez ou augmentez le solde."
        )
    if lots > 100:
        warnings.append("Taille de position supérieure à 100 lots : vérifiez vos paramètres.")

    risk_reward = abs(take_profit - entry) / sl_distance
    potential_loss = risk_amount
    potential_profit = risk_amount * risk_reward

    formulas = [
        "Risque monétaire = Solde × Risque% / 100",
        f"= {balance:.2f} × {risk_pct:.2f} / 100 = {risk_amount:.2f} {data.account_currency.upper()}",
        "Distance SL (pips) = |Entrée − Stop Loss| / Taille du pip",
        f"= |{entry:.6g} − {stop_loss:.6g}| / {spec.pip_size:g} = {sl_pips:.2f} pips",
        "Valeur du pip par lot = " + source,
        f"= {pip_value:.6g} {data.account_currency.upper()} par lot",
        "Taille de position (lots) = Risque monétaire / (Distance SL en pips × Valeur du pip)",
        f"= {risk_amount:.2f} / ({sl_pips:.2f} × {pip_value:.6g}) = {lots:.4f} lots",
        f"Unités = {lots:.4f} × {contract_size:g} = {units:.2f}",
        "R:R = |Take Profit − Entrée| / |Entrée − Stop Loss|",
        f"= |{take_profit:.6g} − {entry:.6g}| / |{entry:.6g} − {stop_loss:.6g}| = {risk_reward:.2f}",
        f"Perte potentielle = {potential_loss:.2f} {data.account_currency.upper()}",
        f"Gain potentiel = {potential_profit:.2f} {data.account_currency.upper()}",
    ]

    return RiskResult(
        instrument=symbol,
        direction=direction,
        account_currency=data.account_currency.upper(),
        balance=balance,
        risk_pct=risk_pct,
        risk_amount=risk_amount,
        entry=entry,
        stop_loss=stop_loss,
        take_profit=take_profit,
        sl_pips=sl_pips,
        pip_size=spec.pip_size,
        pip_value_per_lot=pip_value,
        pip_value_source=source,
        lots=lots,
        units=units,
        risk_reward=risk_reward,
        potential_loss=potential_loss,
        potential_profit=potential_profit,
        warnings=warnings,
        formulas=formulas,
        contract_size=contract_size,
    )


def format_risk_fr(result: RiskResult) -> str:
    lines = [
        f"Instrument : {result.instrument}",
        f"Sens estimé : {result.direction}",
        f"Devise du compte : {result.account_currency}",
        f"Solde : {result.balance:.2f} {result.account_currency}",
        f"Risque : {result.risk_pct:.2f} % = {result.risk_amount:.2f} {result.account_currency}",
        f"Distance Stop Loss : {result.sl_pips:.2f} pips",
        f"Valeur du pip par lot : {result.pip_value_per_lot:.6g} {result.account_currency}",
        f"Taille de position : {result.lots:.4f} lots ({result.units:.2f} unités)",
        f"Ratio Risque/Rendement : 1 : {result.risk_reward:.2f}",
        f"Perte potentielle : {result.potential_loss:.2f} {result.account_currency}",
        f"Gain potentiel : {result.potential_profit:.2f} {result.account_currency}",
    ]
    if result.warnings:
        lines.append("")
        lines.append("Avertissements :")
        for warning in result.warnings:
            lines.append(f"- {warning}")
    lines.append("")
    lines.append("Formules :")
    for formula in result.formulas:
        lines.append(formula)
    lines.append("")
    lines.append(
        "Les spécifications de contrat varient selon le courtier. Vérifiez la valeur du pip, "
        "la taille du lot et les frais avant toute décision."
    )
    return "\n".join(lines)

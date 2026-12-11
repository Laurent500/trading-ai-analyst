"""Curated trading strategies displayed in the application.

These are educational templates, not signals. The AI must still validate any
setup against the screenshot and the user's PDF library.
"""
from __future__ import annotations

from typing import Dict, List

STRATEGIES: List[Dict[str, object]] = [
    {
        "name": "Suivi de tendance (EMA 20/50/200)",
        "category": "Trend Following",
        "timeframes": "H1, H4, D1",
        "description": (
            "Rechercher les replis dans le sens de la tendance principale, avec les EMA "
            "20, 50 et 200 alignées."
        ),
        "entry": [
            "EMA 20 au-dessus de l'EMA 50, elle-même au-dessus de l'EMA 200 pour un biais haussier.",
            "Attendre un repli vers l'EMA 20/50 sans cassure de l'EMA 200.",
            "Entrer après une figure de continuation (engulfing, pin bar, matin/soir).",
        ],
        "invalidation": [
            "Clôture sous l'EMA 200.",
            "Croisement baissier des EMA 20 et 50.",
            "Structure de marché qui passe en sommets/creux plus bas.",
        ],
        "risk": "Risque recommandé : 0,5 % à 1 % par trade. Stop Loss sous le dernier creux.",
    },
    {
        "name": "Breakout et retest",
        "category": "Breakout / Retest",
        "timeframes": "M15, M30, H1, H4",
        "description": (
            "Identifier une zone de résistance/support clé, attendre la cassure, puis "
            "le retest de la zone avant d'entrer."
        ),
        "entry": [
            "Cassure avec clôture au-delà de la zone, idéalement avec expansion de volatilité.",
            "Attendre le retest de la zone cassée (ancienne résistance devenue support).",
            "Confirmer avec une figure de rejet ou une clôture dans le sens de la cassure.",
        ],
        "invalidation": [
            "Retour du prix sous la zone cassée (fausse cassure).",
            "Absence de retest et départ immédiat sans confirmation.",
            "Volume/volatilité insuffisants pour valider la cassure.",
        ],
        "risk": "Stop Loss sous la zone de retest. Éviter les cassures contre la tendance H4/D1.",
    },
    {
        "name": "Supply & Demand (zones institutionnelles)",
        "category": "Supply & Demand",
        "timeframes": "M30, H1, H4, D1",
        "description": (
            "Repérer les zones où le prix a réagi fortement (ordre institutionnel), puis "
            "attendre un retour dans la zone."
        ),
        "entry": [
            "Zone de demande identifiée par une impulsion haussière nette suivie d'une consolidation.",
            "Retour du prix dans la zone avec réaction (rejet, engulfing).",
            "Confirmation par structure de marché ou indicateur visible.",
        ],
        "invalidation": [
            "Clôture franche sous la zone de demande (ou au-dessus de l'offre).",
            "La zone est traversée sans réaction.",
            "Le contexte de tendance contredit la zone.",
        ],
        "risk": "Stop Loss au-delà de la zone, pas au milieu. Risque 0,5 % à 1 %.",
    },
    {
        "name": "Retournement sur support/résistance",
        "category": "Support / Résistance",
        "timeframes": "M15, M30, H1, H4",
        "description": (
            "Identifier un niveau majeur testé plusieurs fois et chercher un retournement "
            "avec confirmation, jamais sur simple contact."
        ),
        "entry": [
            "Niveau testé au moins deux fois avec réactions claires.",
            "Figure de retournement (double bottom/top, tête-épaules, pin bar).",
            "Clôture de confirmation dans le sens du retournement.",
        ],
        "invalidation": [
            "Cassure nette du niveau avec clôture au-delà.",
            "Absence de confirmation : simple contact ne suffit pas.",
            "Divergence de structure par rapport au niveau.",
        ],
        "risk": "Stop Loss au-delà du niveau. Risque réduit (0,5 %) car le retournement est incertain.",
    },
    {
        "name": "Pullback après impulsion (price action)",
        "category": "Price Action",
        "timeframes": "M5, M15, M30, H1",
        "description": (
            "Après une impulsion forte, attendre un repli contrôlé vers une zone de valeur "
            "(Fibonacci 50-61,8 %, EMA, ancien support)."
        ),
        "entry": [
            "Impulsion claire avec clôtures fortes.",
            "Repli vers 50-61,8 % sans casser l'origine de l'impulsion.",
            "Figure de continuation dans la zone de valeur.",
        ],
        "invalidation": [
            "Le repli dépasse 78,6 % ou casse l'origine de l'impulsion.",
            "Structure de marché qui se retourne.",
            "Pas de confirmation : ne pas entrer sur un simple niveau.",
        ],
        "risk": "Stop Loss sous le creux du pullback. Risque 0,5 % à 1 %.",
    },
]


def find_strategy(name: str) -> Dict[str, object] | None:
    for strategy in STRATEGIES:
        if strategy["name"] == name:
            return strategy
    return None

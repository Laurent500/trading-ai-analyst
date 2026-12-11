"""Dark professional theme for Trading AI Analyst."""
from kivy.metrics import dp, sp
from kivy.utils import get_color_from_hex

BG = get_color_from_hex("#0B1220")
BG_SOFT = get_color_from_hex("#0F1A2E")
CARD = get_color_from_hex("#121C30")
CARD_LIGHT = get_color_from_hex("#18253D")
BORDER = get_color_from_hex("#243453")
ACCENT = get_color_from_hex("#F1C40F")
ACCENT_SOFT = get_color_from_hex("#3A3320")
TEXT = get_color_from_hex("#E8ECF4")
MUTED = get_color_from_hex("#93A1B8")
SUCCESS = get_color_from_hex("#2ECC71")
DANGER = get_color_from_hex("#E74C3C")
WARNING = get_color_from_hex("#F39C12")
INFO = get_color_from_hex("#4DA3FF")
WHITE = get_color_from_hex("#FFFFFF")

DECISION_COLORS = {
    "BUY": SUCCESS,
    "SELL": DANGER,
    "WAIT": WARNING,
    "NO_TRADE": MUTED,
}

RADIUS = dp(14)
PADDING = dp(14)
GAP = dp(10)


def font(size: float = 15) -> float:
    return sp(size)

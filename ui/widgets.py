"""Reusable Kivy widgets for the dark UI."""
from __future__ import annotations

from xml.sax.saxutils import escape as xml_escape

from kivy.clock import Clock
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

from . import theme


def esc(value: object) -> str:
    """Escape text for Kivy markup labels."""
    return xml_escape(str(value if value is not None else ""))


class Card(BoxLayout):
    def __init__(self, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("padding", theme.PADDING)
        kwargs.setdefault("spacing", theme.GAP)
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*theme.CARD)
            self._rect = RoundedRectangle(radius=[theme.RADIUS])
            Color(*theme.BORDER)
            self._line = Line(width=1, rounded_rectangle=(0, 0, 0, 0, theme.RADIUS))
        self.bind(pos=self._sync, size=self._sync)
        self.bind(minimum_height=self.setter("height"))

    def _sync(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._line.rounded_rectangle = (
            self.x,
            self.y,
            self.width,
            self.height,
            theme.RADIUS,
        )


class WrappedLabel(Label):
    def __init__(self, **kwargs):
        kwargs.setdefault("markup", True)
        kwargs.setdefault("halign", "left")
        kwargs.setdefault("valign", "top")
        kwargs.setdefault("color", theme.TEXT)
        kwargs.setdefault("font_size", theme.font(14))
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        self.bind(width=self._update_text_size)
        self.bind(texture_size=self._update_height)
        self._update_text_size()

    def _update_text_size(self, *_args):
        self.text_size = (max(1, self.width), None)

    def _update_height(self, *_args):
        self.height = max(theme.font(18), self.texture_size[1])


def title(text: str, size: float = 22) -> WrappedLabel:
    return WrappedLabel(text=f"[b]{text}[/b]", font_size=theme.font(size), color=theme.TEXT)


def subtitle(text: str, size: float = 14) -> WrappedLabel:
    return WrappedLabel(text=text, font_size=theme.font(size), color=theme.MUTED)


def section(text: str) -> WrappedLabel:
    return WrappedLabel(
        text=f"[b][color=#F1C40F]{esc(text)}[/color][/b]",
        font_size=theme.font(15),
    )


class PrimaryButton(Button):
    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", theme.ACCENT)
        kwargs.setdefault("color", theme.BG)
        kwargs.setdefault("bold", True)
        kwargs.setdefault("font_size", theme.font(15))
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(46))
        super().__init__(**kwargs)


class GhostButton(Button):
    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", theme.CARD_LIGHT)
        kwargs.setdefault("color", theme.TEXT)
        kwargs.setdefault("font_size", theme.font(14))
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(42))
        super().__init__(**kwargs)


class DangerButton(Button):
    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", theme.DANGER)
        kwargs.setdefault("color", theme.WHITE)
        kwargs.setdefault("bold", True)
        kwargs.setdefault("font_size", theme.font(14))
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(42))
        super().__init__(**kwargs)


class Input(TextInput):
    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_active", "")
        kwargs.setdefault("background_color", theme.CARD_LIGHT)
        kwargs.setdefault("foreground_color", theme.TEXT)
        kwargs.setdefault("cursor_color", theme.ACCENT)
        kwargs.setdefault("hint_text_color", theme.MUTED)
        kwargs.setdefault("font_size", theme.font(15))
        kwargs.setdefault("padding", [dp(10), dp(10)])
        kwargs.setdefault("multiline", False)
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(44))
        super().__init__(**kwargs)


class DarkSpinner(Spinner):
    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", theme.CARD_LIGHT)
        kwargs.setdefault("color", theme.TEXT)
        kwargs.setdefault("font_size", theme.font(14))
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(44))
        super().__init__(**kwargs)


class ScrollBody(ScrollView):
    def __init__(self, **kwargs):
        kwargs.setdefault("bar_width", dp(4))
        kwargs.setdefault("bar_color", theme.ACCENT)
        kwargs.setdefault("bar_inactive_color", theme.BORDER)
        kwargs.setdefault("effect_cls", "ScrollEffect")
        super().__init__(**kwargs)
        self.box = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=theme.GAP,
            padding=dp(14),
        )
        self.box.bind(minimum_height=self.box.setter("height"))
        self.add_widget(self.box)


class LoadingLabel(Label):
    """Small animated loading indicator."""

    def __init__(self, **kwargs):
        kwargs.setdefault("color", theme.ACCENT)
        kwargs.setdefault("font_size", theme.font(15))
        kwargs.setdefault("bold", True)
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(28))
        super().__init__(**kwargs)
        self._base = ""
        self._event = None
        self._dots = 0

    def start(self, text: str = "Analyse en cours") -> None:
        self._base = text
        self._dots = 1
        self.text = self._base + "."
        self.opacity = 1
        if self._event:
            self._event.cancel()
        self._event = Clock.schedule_interval(self._tick, 0.45)

    def stop(self) -> None:
        if self._event:
            self._event.cancel()
            self._event = None
        self.opacity = 0
        self.text = ""

    def _tick(self, *_args):
        self._dots = (self._dots % 3) + 1
        self.text = self._base + "." * self._dots


class StatCard(Card):
    def __init__(self, label: str, value: str, color=None, **kwargs):
        kwargs.setdefault("size_hint_x", 1)
        super().__init__(**kwargs)
        self.value_label = WrappedLabel(
            text=f"[b]{esc(value)}[/b]",
            font_size=theme.font(24),
            color=color or theme.ACCENT,
            halign="center",
        )
        self.value_label.bind(width=lambda *_a: setattr(
            self.value_label, "text_size", (self.value_label.width, None)
        ))
        caption = WrappedLabel(
            text=esc(label),
            font_size=theme.font(12),
            color=theme.MUTED,
            halign="center",
        )
        self.add_widget(self.value_label)
        self.add_widget(caption)
        self.height = dp(86)


class KeyValueRow(BoxLayout):
    def __init__(self, key: str, value: str, value_color=None, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(24))
        kwargs.setdefault("spacing", dp(8))
        super().__init__(**kwargs)
        left = Label(
            text=key,
            color=theme.MUTED,
            font_size=theme.font(13),
            size_hint_x=0.42,
            halign="left",
            valign="middle",
        )
        left.bind(size=lambda *_a: setattr(left, "text_size", (left.width, None)))
        right = Label(
            text=value,
            color=value_color or theme.TEXT,
            font_size=theme.font(13),
            size_hint_x=0.58,
            halign="right",
            valign="middle",
            bold=True,
        )
        right.bind(size=lambda *_a: setattr(right, "text_size", (right.width, None)))
        self.add_widget(left)
        self.add_widget(right)

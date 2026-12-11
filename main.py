"""Trading AI Analyst - Kivy application entry point.

The application is an analysis and decision-support tool. It never places
orders, never connects to a trading account and never promises profits.
"""
from __future__ import annotations

import os
import threading

from kivy.config import Config

Config.set("graphics", "resizable", "1")
Config.set("kivy", "exit_on_escape", "0")

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.screenmanager import ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.utils import get_color_from_hex

from app.ai_engine import AIConfig
from app.config import APP_NAME, APP_VERSION, Settings, app_data_dir, is_android, subdir
from app.database import Database
from ui import theme
from ui.screens import SCREEN_CLASSES


NAV_ITEMS = [
    ("dashboard", "Accueil"),
    ("analyze", "Analyser"),
    ("pdf", "PDF"),
    ("chat", "Assistant"),
    ("strategies", "Stratégies"),
    ("risk", "Risque"),
    ("history", "Historique"),
    ("settings", "Réglages"),
]


class Root(BoxLayout):
    def __init__(self, app, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.app = app

        header = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(52),
            padding=[dp(14), dp(6)],
            spacing=dp(8),
        )
        header_title = Label(
            text=f"[b]{APP_NAME}[/b]",
            markup=True,
            color=theme.TEXT,
            font_size=theme.font(18),
            halign="left",
            valign="middle",
        )
        header_title.bind(
            size=lambda *_a: setattr(header_title, "text_size", (header_title.width, None))
        )
        header.add_widget(header_title)
        version = Label(
            text=f"v{APP_VERSION}",
            color=theme.MUTED,
            font_size=theme.font(11),
            size_hint_x=None,
            width=dp(44),
        )
        header.add_widget(version)
        self.add_widget(header)

        self.manager = ScreenManager()
        for name, screen_class in SCREEN_CLASSES.items():
            screen = screen_class(app=self.app, name=name)
            self.manager.add_widget(screen)
        self.add_widget(self.manager)

        self.toast = Label(
            text="",
            markup=True,
            color=theme.ACCENT,
            font_size=theme.font(12),
            size_hint_y=None,
            height=0,
            halign="center",
            valign="middle",
        )
        self.toast.bind(size=lambda *_a: setattr(self.toast, "text_size", (self.toast.width, None)))
        self.add_widget(self.toast)

        nav_scroll = ScrollView(
            size_hint_y=None,
            height=dp(62),
            do_scroll_y=False,
            do_scroll_x=True,
            bar_width=dp(3),
            bar_color=theme.ACCENT,
        )
        self.nav_box = BoxLayout(
            orientation="horizontal",
            size_hint_x=None,
            size_hint_y=None,
            height=dp(62),
            spacing=dp(4),
            padding=[dp(6), dp(6)],
        )
        self.nav_box.bind(minimum_width=self.nav_box.setter("width"))
        self.nav_buttons = {}
        for name, label in NAV_ITEMS:
            button = Button(
                text=label,
                background_normal="",
                background_down="",
                background_color=theme.CARD,
                color=theme.TEXT,
                font_size=theme.font(12),
                size_hint_x=None,
                size_hint_y=None,
                width=dp(96),
                height=dp(46),
            )
            button.bind(on_release=lambda _b, target=name: self.app.go(target))
            self.nav_buttons[name] = button
            self.nav_box.add_widget(button)
        nav_scroll.add_widget(self.nav_box)
        self.add_widget(nav_scroll)

        self._toast_event = None

    def set_active(self, name: str) -> None:
        for key, button in self.nav_buttons.items():
            if key == name:
                button.background_color = theme.ACCENT
                button.color = theme.BG
            else:
                button.background_color = theme.CARD
                button.color = theme.TEXT

    def show_toast(self, message: str) -> None:
        self.toast.text = message
        self.toast.height = dp(30)
        if self._toast_event:
            self._toast_event.cancel()
        self._toast_event = Clock.schedule_once(self._hide_toast, 4.5)

    def _hide_toast(self, *_args):
        self.toast.text = ""
        self.toast.height = 0


class TradingAIApp(App):
    title = APP_NAME

    def build(self):
        Window.clearcolor = get_color_from_hex("#0B1220")
        if not is_android():
            # Keep the desktop preview window inside the screen.
            try:
                screen_w, screen_h = Window.system_size
                width = min(430, int(screen_w * 0.5))
                height = min(880, int(screen_h * 0.9))
                Window.size = (max(360, width), max(600, height))
            except Exception:
                Window.size = (430, 880)
        self.settings = Settings()
        self.db = Database(os.path.join(app_data_dir(), "trading_ai_analyst.db"))
        self.images_dir = subdir("images")
        self.pdf_dir = subdir("pdfs")
        self.current_analysis = None
        self.root_widget = Root(self)
        Window.bind(on_keyboard=self._on_keyboard)
        Clock.schedule_once(lambda _dt: self.go("dashboard"), 0)
        return self.root_widget

    # ------------------------------------------------------------------ navigation
    def go(self, name: str) -> None:
        if name not in SCREEN_CLASSES:
            return
        self.root_widget.manager.current = name
        self.root_widget.set_active(name)
        screen = self.root_widget.manager.get_screen(name)
        refresh = getattr(screen, "refresh", None)
        if callable(refresh):
            try:
                refresh()
            except Exception as exc:
                self.notify(f"Erreur d'affichage : {exc}")

    def notify(self, message: str) -> None:
        try:
            self.root_widget.show_toast(str(message))
        except Exception:
            pass

    def refresh_dashboard(self) -> None:
        screen = self.root_widget.manager.get_screen("dashboard")
        refresh = getattr(screen, "refresh", None)
        if callable(refresh):
            refresh()

    def _on_keyboard(self, _window, key, *_args):
        if key == 27:  # Escape / Android back
            if self.root_widget.manager.current != "dashboard":
                self.go("dashboard")
                return True
        return False

    # ------------------------------------------------------------------ async
    def run_async(self, work, on_success, on_error) -> None:
        def runner():
            try:
                result = work()
            except Exception as exc:  # noqa: BLE001 - surfaced to the UI
                Clock.schedule_once(lambda _dt: on_error(exc))
            else:
                Clock.schedule_once(lambda _dt: on_success(result))

        threading.Thread(target=runner, daemon=True).start()

    # ------------------------------------------------------------------ config
    def ai_config(self) -> AIConfig:
        settings = self.settings
        return AIConfig(
            mode=str(settings.get("ai_mode", "direct")),
            base_url=str(settings.get("api_base_url", "https://api.openai.com/v1")),
            model=str(settings.get("api_model", "gpt-4o-mini")),
            api_key=settings.get_api_key(),
            backend_url=str(settings.get("backend_url", "")),
            backend_token=settings.get_backend_token(),
            timeout=int(settings.get("request_timeout", 90)),
        )

    def on_pause(self):
        return True

    def on_resume(self):
        return True


if __name__ == "__main__":
    TradingAIApp().run()

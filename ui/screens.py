"""Kivy screens for Trading AI Analyst."""
from __future__ import annotations

import os
from datetime import datetime

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from app import ai_engine, pdf_library, risk
from app.analysis import (
    PAIRS,
    TIMEFRAMES,
    AnalysisError,
    extract_json,
    format_result_fr,
    parse_analysis,
)
from app.security import SecurityError, validate_image
from app.strategies import STRATEGIES
from . import theme
from .widgets import (
    Card,
    DangerButton,
    DarkSpinner,
    GhostButton,
    Input,
    KeyValueRow,
    LoadingLabel,
    PrimaryButton,
    ScrollBody,
    StatCard,
    WrappedLabel,
    esc,
    section,
    subtitle,
    title,
)


def _popup(title_text: str, content, height: float = 0.86) -> Popup:
    popup = Popup(
        title=title_text,
        content=content,
        size_hint=(0.94, height),
        background_color=theme.CARD,
        separator_color=theme.ACCENT,
        title_size=theme.font(15),
        title_align="center",
    )
    return popup


def _confirm(message: str, on_yes) -> Popup:
    content = BoxLayout(orientation="vertical", spacing=dp(12), padding=dp(14))
    content.add_widget(WrappedLabel(text=message))
    buttons = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
    cancel = GhostButton(text="Annuler")
    yes = DangerButton(text="Confirmer")
    buttons.add_widget(cancel)
    buttons.add_widget(yes)
    content.add_widget(buttons)
    popup = _popup("Confirmation", content, height=0.42)
    cancel.bind(on_release=lambda *_a: popup.dismiss())
    yes.bind(on_release=lambda *_a: (popup.dismiss(), on_yes()))
    popup.open()
    return popup


def _open_filechooser(screen: Screen, on_select, filters=None) -> None:
    filters = filters or []
    try:
        from plyer import filechooser

        filechooser.open_file(on_selection=on_select, filters=filters)
        return
    except Exception:
        pass

    from kivy.uix.filechooser import FileChooserListView

    content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
    start = os.path.expanduser("~")
    chooser = FileChooserListView(path=start, filters=filters, dirselect=False)
    content.add_widget(chooser)
    buttons = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
    cancel = GhostButton(text="Annuler")
    choose = PrimaryButton(text="Choisir")
    buttons.add_widget(cancel)
    buttons.add_widget(choose)
    content.add_widget(buttons)
    popup = _popup("Choisir un fichier", content, height=0.9)

    def do_choose(*_args):
        selection = chooser.selection
        if selection:
            popup.dismiss()
            on_select(selection)

    cancel.bind(on_release=lambda *_a: popup.dismiss())
    choose.bind(on_release=do_choose)
    popup.open()


class DashboardScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.body = ScrollBody()
        self.add_widget(self.body)

    def refresh(self) -> None:
        self.body.box.clear_widgets()
        stats = self.app.db.stats()
        last = stats.get("last")
        self.body.box.add_widget(title("Tableau de bord"))
        self.body.box.add_widget(
            subtitle("Analyse technique assistée par IA — décisions manuelles uniquement.")
        )

        row = GridLayout(cols=3, spacing=dp(8), size_hint_y=None)
        row.bind(minimum_height=row.setter("height"))
        row.add_widget(StatCard("Analyses", str(stats["analyses"])))
        row.add_widget(StatCard("PDF", str(stats["pdfs"]), color=theme.INFO))
        decision = last["decision"] if last else "—"
        row.add_widget(
            StatCard(
                "Dernière décision",
                decision,
                color=theme.DECISION_COLORS.get(decision, theme.MUTED),
            )
        )
        self.body.box.add_widget(row)

        if last:
            card = Card()
            card.add_widget(section("Dernière analyse"))
            card.add_widget(KeyValueRow("Paire", str(last["pair"])))
            card.add_widget(KeyValueRow("Unité de temps", str(last["timeframe"])))
            card.add_widget(KeyValueRow("Date", str(last["created_at"])[:19].replace("T", " ")))
            self.body.box.add_widget(card)

        self.body.box.add_widget(section("Actions rapides"))
        grid = GridLayout(cols=2, spacing=dp(8), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        actions = [
            ("Analyser un graphique", "analyze"),
            ("Bibliothèque PDF", "pdf"),
            ("Assistant IA", "chat"),
            ("Gestion du risque", "risk"),
            ("Stratégies", "strategies"),
            ("Historique", "history"),
        ]
        for label, target in actions:
            button = GhostButton(text=label, height=dp(52))
            button.bind(on_release=lambda _b, name=target: self.app.go(name))
            grid.add_widget(button)
        self.body.box.add_widget(grid)

        disclaimer = Card()
        disclaimer.add_widget(section("Avertissement"))
        disclaimer.add_widget(
            WrappedLabel(
                text=esc(
                    "Aucun ordre automatique. Aucune connexion à un compte de trading. "
                    "Aucune garantie de profit. L'application est un outil d'analyse et "
                    "d'aide à la décision : vous restez seul responsable de vos trades."
                ),
                color=theme.MUTED,
                font_size=theme.font(12),
            )
        )
        self.body.box.add_widget(disclaimer)


class AnalyzeScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.image_path = None
        self.current_result = None
        self.body = ScrollBody()
        self.add_widget(self.body)
        self._build()

    def _build(self) -> None:
        box = self.body.box
        box.add_widget(title("Analyser un graphique"))
        box.add_widget(
            subtitle(
                "Importez une capture lisible. En appuyant sur Analyser, la capture est envoyée "
                "au service d'IA configuré, avec votre autorisation."
            )
        )

        preview_card = Card()
        self.preview_image = Image(
            source="",
            fit_mode="contain",
            size_hint_y=None,
            height=dp(220),
            opacity=0,
        )
        self.preview_hint = WrappedLabel(
            text="Aucune image sélectionnée.\nChoisissez une capture PNG ou JPEG.",
            color=theme.MUTED,
            halign="center",
        )
        preview_card.add_widget(self.preview_image)
        preview_card.add_widget(self.preview_hint)
        box.add_widget(preview_card)

        buttons = GridLayout(cols=2, spacing=dp(8), size_hint_y=None, height=dp(46))
        gallery = GhostButton(text="Galerie / Fichier")
        camera = GhostButton(text="Prendre une photo")
        gallery.bind(on_release=lambda *_a: self.choose_image())
        camera.bind(on_release=lambda *_a: self.take_photo())
        buttons.add_widget(gallery)
        buttons.add_widget(camera)
        box.add_widget(buttons)

        controls = Card()
        controls.add_widget(section("Paramètres de l'analyse"))
        controls.add_widget(WrappedLabel(text="Paire", color=theme.MUTED, font_size=theme.font(12)))
        self.pair_spinner = DarkSpinner(values=PAIRS, text="EUR/USD")
        controls.add_widget(self.pair_spinner)
        controls.add_widget(WrappedLabel(text="Unité de temps", color=theme.MUTED, font_size=theme.font(12)))
        self.tf_spinner = DarkSpinner(values=TIMEFRAMES, text="H1")
        controls.add_widget(self.tf_spinner)
        box.add_widget(controls)

        self.analyze_button = PrimaryButton(text="Lancer l'analyse IA")
        self.analyze_button.bind(on_release=lambda *_a: self.start_analysis())
        box.add_widget(self.analyze_button)

        self.loading = LoadingLabel()
        self.loading.stop()
        box.add_widget(self.loading)

        self.result_card = Card()
        self.result_card.add_widget(section("Résultat de l'analyse"))
        self.result_box = BoxLayout(
            orientation="vertical", size_hint_y=None, spacing=dp(8)
        )
        self.result_box.bind(minimum_height=self.result_box.setter("height"))
        self.result_box.add_widget(
            WrappedLabel(
                text="Aucune analyse pour le moment. Importez une capture puis lancez l'analyse.",
                color=theme.MUTED,
            )
        )
        self.result_card.add_widget(self.result_box)
        box.add_widget(self.result_card)

    def choose_image(self) -> None:
        _open_filechooser(
            self,
            self._selected_image,
            filters=[("Images", "*.png;*.jpg;*.jpeg;*.webp"), ("Tous", "*.*")],
        )

    def _selected_image(self, selection) -> None:
        if not selection:
            return
        path = selection[0] if isinstance(selection, (list, tuple)) else selection
        self.set_image(path)

    def set_image(self, path: str) -> None:
        try:
            validate_image(path)
            extension = os.path.splitext(path)[1].lower() or ".png"
            destination = os.path.join(
                self.app.images_dir,
                f"chart-{datetime.now().strftime('%Y%m%d-%H%M%S')}{extension}",
            )
            with open(path, "rb") as source, open(destination, "wb") as target:
                target.write(source.read())
            self.image_path = destination
            self.preview_image.source = destination
            self.preview_image.reload()
            self.preview_image.opacity = 1
            self.preview_hint.text = ""
            self.app.notify("Image importée. Sélectionnez la paire et l'unité de temps.")
        except (SecurityError, OSError) as exc:
            self.app.notify(f"Image refusée : {exc}")

    def take_photo(self) -> None:
        try:
            from plyer import camera

            destination = os.path.join(
                self.app.images_dir,
                f"photo-{datetime.now().strftime('%Y%m%d-%H%M%S')}.jpg",
            )
            camera.take_picture(
                filename=destination,
                on_complete=lambda path: Clock.schedule_once(
                    lambda _dt: self.set_image(path) if path else None
                ),
            )
        except Exception as exc:
            self.app.notify(f"Appareil photo indisponible : {exc}")

    def start_analysis(self) -> None:
        if not self.image_path:
            self.app.notify("Importez d'abord une capture d'écran.")
            return
        if not self.app.settings.is_ai_configured():
            self.app.notify("Configurez la clé API ou le backend dans Paramètres.")
            self.app.go("settings")
            return

        pair = self.pair_spinner.text
        timeframe = self.tf_spinner.text
        config = self.app.ai_config()
        image_path = self.image_path
        pdfs = self.app.db.list_pdfs()
        context = pdf_library.build_context(
            f"{pair} {timeframe} stratégie structure support résistance",
            pdfs,
            int(self.app.settings.get("pdf_context_chars", 6000)),
        )

        self.analyze_button.disabled = True
        self.analyze_button.text = "Analyse en cours..."
        self.loading.start("Analyse IA en cours")
        self.result_box.clear_widgets()
        self.result_box.add_widget(
            WrappedLabel(text="Lecture de la capture et application des règles...", color=theme.MUTED)
        )

        def work():
            raw = ai_engine.analyze_chart(config, image_path, pair, timeframe, context)
            data = extract_json(raw)
            return parse_analysis(data, pair, timeframe)

        self.app.run_async(work, self._analysis_success, self._analysis_error)

    def _analysis_success(self, result) -> None:
        self.current_result = result
        self.app.current_analysis = result
        try:
            self.app.db.add_analysis(result.to_record(self.image_path))
        except Exception as exc:
            self.app.notify(f"Analyse OK mais sauvegarde impossible : {exc}")
        self.render_result(result)
        self.analyze_button.disabled = False
        self.analyze_button.text = "Lancer l'analyse IA"
        self.loading.stop()
        self.app.notify("Analyse terminée. Résultat enregistré dans l'historique.")

    def _analysis_error(self, error) -> None:
        self.analyze_button.disabled = False
        self.analyze_button.text = "Lancer l'analyse IA"
        self.loading.stop()
        self.result_box.clear_widgets()
        self.result_box.add_widget(
            WrappedLabel(
                text=f"[color=#E74C3C][b]Erreur[/b][/color]\n{esc(error)}",
                color=theme.TEXT,
            )
        )
        self.app.notify(f"Analyse impossible : {error}")

    def render_result(self, result) -> None:
        self.result_box.clear_widgets()
        color = theme.DECISION_COLORS.get(result.decision, theme.MUTED)
        self.result_box.add_widget(
            WrappedLabel(
                text=f"[b][color=#{'%02X%02X%02X' % (int(color[0]*255), int(color[1]*255), int(color[2]*255))}]"
                f"DÉCISION : {esc(result.decision)}[/color][/b]",
                font_size=theme.font(18),
            )
        )
        self.result_box.add_widget(
            WrappedLabel(text=esc(format_result_fr(result)), font_size=theme.font(13))
        )


class PdfScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.body = ScrollBody()
        self.add_widget(self.body)
        self._build()

    def _build(self) -> None:
        box = self.body.box
        box.add_widget(title("Bibliothèque PDF"))
        box.add_widget(
            subtitle(
                "Importez vos cours et stratégies. Le texte est extrait localement, puis utilisé "
                "comme source B pour l'IA."
            )
        )

        import_card = Card()
        import_card.add_widget(section("Importer un PDF"))
        row = GridLayout(cols=2, spacing=dp(8), size_hint_y=None, height=dp(44))
        self.category_spinner = DarkSpinner(values=pdf_library.DEFAULT_CATEGORIES, text="Général")
        import_button = PrimaryButton(text="Choisir un PDF")
        import_button.bind(on_release=lambda *_a: self.import_pdf())
        row.add_widget(self.category_spinner)
        row.add_widget(import_button)
        import_card.add_widget(row)
        box.add_widget(import_card)

        search_card = Card()
        search_card.add_widget(section("Rechercher"))
        self.search_input = Input(hint_text="Mot-clé, stratégie, concept...")
        search_button = GhostButton(text="Rechercher")
        search_button.bind(on_release=lambda *_a: self.refresh())
        search_card.add_widget(self.search_input)
        search_card.add_widget(search_button)
        box.add_widget(search_card)

        self.list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10))
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        box.add_widget(self.list_box)

    def refresh(self) -> None:
        self.list_box.clear_widgets()
        query = self.search_input.text.strip() if hasattr(self, "search_input") else ""
        category = self.category_spinner.text if hasattr(self, "category_spinner") else None
        pdfs = self.app.db.list_pdfs(category=category if category != "Toutes" else None, query=query)
        if not pdfs:
            self.list_box.add_widget(
                WrappedLabel(text="Aucun PDF importé pour le moment.", color=theme.MUTED)
            )
            return
        for record in pdfs:
            card = Card()
            card.add_widget(
                WrappedLabel(
                    text=f"[b]{esc(record['title'])}[/b]",
                    font_size=theme.font(15),
                )
            )
            card.add_widget(
                WrappedLabel(
                    text=f"Catégorie : {esc(record['category'])} · {record.get('pages', 0)} page(s)",
                    color=theme.MUTED,
                    font_size=theme.font(12),
                )
            )
            actions = GridLayout(cols=2, spacing=dp(8), size_hint_y=None, height=dp(42))
            open_button = GhostButton(text="Ouvrir")
            delete_button = DangerButton(text="Supprimer")
            open_button.bind(on_release=lambda _b, r=record: self.open_pdf(r))
            delete_button.bind(on_release=lambda _b, r=record: self.delete_pdf(r))
            actions.add_widget(open_button)
            actions.add_widget(delete_button)
            card.add_widget(actions)
            self.list_box.add_widget(card)

    def import_pdf(self) -> None:
        category = self.category_spinner.text

        def selected(selection):
            if not selection:
                return
            path = selection[0] if isinstance(selection, (list, tuple)) else selection

            def work():
                return pdf_library.import_pdf(
                    self.app.db, path, self.app.pdf_dir, category=category
                )

            self.app.notify("Import et extraction du texte en cours...")
            self.app.run_async(work, self._import_success, self._import_error)

        _open_filechooser(self, selected, filters=[("PDF", "*.pdf")])

    def _import_success(self, record) -> None:
        self.app.notify(f"PDF importé : {record.get('title', 'document')}")
        self.refresh()

    def _import_error(self, error) -> None:
        self.app.notify(f"Import impossible : {error}")

    def open_pdf(self, record) -> None:
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        scroll = ScrollView()
        text = record.get("text_content") or "Aucun texte extrait."
        label = WrappedLabel(text=esc(text[:60000]), font_size=theme.font(12), size_hint_y=None)
        label.bind(width=lambda *_a: setattr(label, "text_size", (label.width, None)))
        scroll.add_widget(label)
        content.add_widget(scroll)
        close = PrimaryButton(text="Fermer", size_hint_y=None, height=dp(44))
        content.add_widget(close)
        popup = _popup(record.get("title", "PDF"), content)
        close.bind(on_release=lambda *_a: popup.dismiss())
        popup.open()

    def delete_pdf(self, record) -> None:
        def do_delete():
            pdf_library.delete_pdf(self.app.db, int(record["id"]))
            self.app.notify("PDF supprimé.")
            self.refresh()

        _confirm(f"Supprimer « {record['title']} » ?", do_delete)


class ChatScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self._build()
        self.load_history()

    def _build(self) -> None:
        root = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        header = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        header.add_widget(title("Assistant IA"))
        header.add_widget(
            subtitle("Posez vos questions. L'assistant distingue connaissances générales, PDF et analyse.")
        )
        root.add_widget(header)

        self.scroll = ScrollView(bar_width=dp(4), bar_color=theme.ACCENT)
        self.chat_box = BoxLayout(
            orientation="vertical", size_hint_y=None, spacing=dp(8), padding=dp(4)
        )
        self.chat_box.bind(minimum_height=self.chat_box.setter("height"))
        self.scroll.add_widget(self.chat_box)
        root.add_widget(self.scroll)

        quick = GridLayout(cols=2, spacing=dp(6), size_hint_y=None)
        quick.bind(minimum_height=quick.setter("height"))
        prompts = [
            "Pourquoi ce signal est-il un BUY ?",
            "Explique ce Stop Loss.",
            "Différence support et résistance ?",
            "Explique cette stratégie en malgache.",
        ]
        for prompt in prompts:
            button = GhostButton(text=prompt, height=dp(38), font_size=theme.font(11))
            button.bind(on_release=lambda _b, text=prompt: self._quick(text))
            quick.add_widget(button)
        root.add_widget(quick)

        bottom = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.input = Input(hint_text="Votre question...")
        self.send_button = PrimaryButton(text="Envoyer", size_hint_x=0.32)
        self.send_button.bind(on_release=lambda *_a: self.send())
        bottom.add_widget(self.input)
        bottom.add_widget(self.send_button)
        root.add_widget(bottom)

        self.loading = LoadingLabel()
        self.loading.stop()
        root.add_widget(self.loading)
        self.add_widget(root)

    def load_history(self) -> None:
        self.chat_box.clear_widgets()
        rows = self.app.db.list_chat(None, limit=100)
        if not rows:
            self.chat_box.add_widget(
                WrappedLabel(
                    text="Posez une question sur une analyse, un concept ou vos PDF.",
                    color=theme.MUTED,
                )
            )
        for row in rows:
            self._add_bubble(row["role"], row["content"])

    def _add_bubble(self, role: str, text: str) -> None:
        if role == "user":
            prefix = "[color=#F1C40F][b]Vous[/b][/color]"
        else:
            prefix = "[color=#4DA3FF][b]Assistant[/b][/color]"
        label = WrappedLabel(
            text=prefix + "\n" + esc(text),
            font_size=theme.font(13),
        )
        card = Card()
        card.add_widget(label)
        self.chat_box.add_widget(card)
        Clock.schedule_once(lambda _dt: setattr(self.scroll, "scroll_y", 0), 0.1)

    def _quick(self, text: str) -> None:
        self.input.text = text
        self.send()

    def send(self) -> None:
        question = self.input.text.strip()
        if not question:
            return
        self.input.text = ""
        self._add_bubble("user", question)
        self.app.db.add_chat(None, "user", question)

        history = self.app.db.list_chat(None, limit=20)
        analysis_context = ""
        if self.app.current_analysis is not None:
            analysis_context = format_result_fr(self.app.current_analysis)
        pdf_context = pdf_library.build_context(
            question,
            self.app.db.list_pdfs(),
            int(self.app.settings.get("pdf_context_chars", 6000)),
        )
        config = self.app.ai_config()
        self.send_button.disabled = True
        self.loading.start("Réponse de l'assistant")

        def work():
            return ai_engine.chat(config, history, question, analysis_context, pdf_context)

        def success(answer):
            self.send_button.disabled = False
            self.loading.stop()
            self.app.db.add_chat(None, "assistant", answer)
            self._add_bubble("assistant", answer)

        def failure(error):
            self.send_button.disabled = False
            self.loading.stop()
            message = f"Erreur : {error}"
            self.app.db.add_chat(None, "assistant", message)
            self._add_bubble("assistant", message)

        self.app.run_async(work, success, failure)


class StrategiesScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.body = ScrollBody()
        self.add_widget(self.body)

    def refresh(self) -> None:
        box = self.body.box
        box.clear_widgets()
        box.add_widget(title("Stratégies de trading"))
        box.add_widget(
            subtitle(
                "Modèles éducatifs. Aucune stratégie n'est un signal : l'IA doit confirmer "
                "chaque condition sur la capture et vos PDF."
            )
        )
        for strategy in STRATEGIES:
            card = Card()
            card.add_widget(WrappedLabel(text=f"[b]{esc(strategy['name'])}[/b]", font_size=theme.font(16)))
            card.add_widget(
                WrappedLabel(
                    text=f"{esc(strategy['category'])} · {esc(strategy['timeframes'])}",
                    color=theme.MUTED,
                    font_size=theme.font(12),
                )
            )
            card.add_widget(WrappedLabel(text=esc(strategy["description"])))
            card.add_widget(section("Conditions d'entrée"))
            for item in strategy["entry"]:
                card.add_widget(WrappedLabel(text="• " + esc(item), color=theme.TEXT, font_size=theme.font(12)))
            card.add_widget(section("Invalidation"))
            for item in strategy["invalidation"]:
                card.add_widget(WrappedLabel(text="• " + esc(item), color=theme.MUTED, font_size=theme.font(12)))
            card.add_widget(WrappedLabel(text=esc(strategy["risk"]), color=theme.WARNING, font_size=theme.font(12)))
            box.add_widget(card)


class RiskScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.body = ScrollBody()
        self.add_widget(self.body)
        self._build()

    def _build(self) -> None:
        box = self.body.box
        box.add_widget(title("Gestion du risque"))
        box.add_widget(
            subtitle(
                "Calcul déterministe basé sur vos chiffres. Vérifiez les spécifications de votre "
                "courtier : les tailles de lot et valeurs de pip varient."
            )
        )

        form = Card()
        settings = self.app.settings
        self.balance_input = Input(text=str(settings.get("account_balance", 1000)))
        self.instrument_spinner = DarkSpinner(values=risk.SUPPORTED_INSTRUMENTS, text="EUR/USD")
        self.currency_spinner = DarkSpinner(values=risk.ACCOUNT_CURRENCIES, text=str(settings.get("account_currency", "USD")))
        self.entry_input = Input(hint_text="Prix d'entrée")
        self.sl_input = Input(hint_text="Stop Loss")
        self.tp_input = Input(hint_text="Take Profit")
        self.risk_input = Input(text=str(settings.get("default_risk_pct", 0.5)))
        self.pip_value_input = Input(hint_text="Valeur du pip / lot (optionnel)")
        self.conversion_input = Input(hint_text="Taux de conversion (optionnel)")

        for label_text, widget in [
            ("Solde du compte", self.balance_input),
            ("Instrument", self.instrument_spinner),
            ("Devise du compte", self.currency_spinner),
            ("Prix d'entrée", self.entry_input),
            ("Stop Loss", self.sl_input),
            ("Take Profit", self.tp_input),
            ("Risque (%)", self.risk_input),
            ("Valeur du pip par lot (override courtier)", self.pip_value_input),
            ("Taux de conversion vers la devise du compte", self.conversion_input),
        ]:
            form.add_widget(WrappedLabel(text=label_text, color=theme.MUTED, font_size=theme.font(12)))
            form.add_widget(widget)
        box.add_widget(form)

        calculate = PrimaryButton(text="Calculer la position")
        calculate.bind(on_release=lambda *_a: self.calculate())
        box.add_widget(calculate)

        self.result_card = Card()
        self.result_card.add_widget(section("Résultat"))
        self.result_label = WrappedLabel(
            text="Renseignez les prix pour obtenir la taille de position.",
            color=theme.MUTED,
        )
        self.result_card.add_widget(self.result_label)
        box.add_widget(self.result_card)

    @staticmethod
    def _number(text: str, label: str) -> float:
        value = text.strip().replace(",", ".")
        if not value:
            raise risk.RiskError(f"{label} manquant.")
        try:
            return float(value)
        except ValueError as exc:
            raise risk.RiskError(f"{label} invalide : {text}") from exc

    def calculate(self) -> None:
        try:
            pip_override = None
            if self.pip_value_input.text.strip():
                pip_override = self._number(self.pip_value_input.text, "Valeur du pip")
            conversion = None
            if self.conversion_input.text.strip():
                conversion = self._number(self.conversion_input.text, "Taux de conversion")
            data = risk.RiskInput(
                balance=self._number(self.balance_input.text, "Solde"),
                instrument=self.instrument_spinner.text,
                entry=self._number(self.entry_input.text, "Entrée"),
                stop_loss=self._number(self.sl_input.text, "Stop Loss"),
                take_profit=self._number(self.tp_input.text, "Take Profit"),
                risk_pct=self._number(self.risk_input.text, "Risque %"),
                account_currency=self.currency_spinner.text,
                pip_value_per_lot=pip_override,
                conversion_rate=conversion,
            )
            result = risk.calculate_risk(data)
            self.result_label.text = esc(risk.format_risk_fr(result))
            self.app.settings.update(
                {
                    "account_balance": data.balance,
                    "default_risk_pct": data.risk_pct,
                    "account_currency": data.account_currency,
                }
            )
            self.app.settings.save()
            self.app.notify("Calcul effectué. Vérifiez les hypothèses de contrat.")
        except risk.RiskError as exc:
            self.result_label.text = f"[color=#E74C3C]{esc(exc)}[/color]"
            self.app.notify(f"Calcul impossible : {exc}")
        except Exception as exc:
            self.result_label.text = f"[color=#E74C3C]Erreur inattendue : {esc(exc)}[/color]"
            self.app.notify("Erreur de calcul.")


class HistoryScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.body = ScrollBody()
        self.add_widget(self.body)
        self.list_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10))
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.body.box.add_widget(title("Historique des analyses"))
        self.body.box.add_widget(self.list_box)

    def refresh(self) -> None:
        self.list_box.clear_widgets()
        rows = self.app.db.list_analyses(limit=200)
        if not rows:
            self.list_box.add_widget(WrappedLabel(text="Aucune analyse enregistrée.", color=theme.MUTED))
            return
        clear = DangerButton(text="Effacer tout l'historique")
        clear.bind(on_release=lambda *_a: self.clear_all())
        self.list_box.add_widget(clear)
        for record in rows:
            card = Card()
            decision = str(record.get("decision", "NO_TRADE"))
            color = theme.DECISION_COLORS.get(decision, theme.MUTED)
            card.add_widget(
                WrappedLabel(
                    text=f"[b]{esc(record.get('pair', ''))} · {esc(record.get('timeframe', ''))}[/b]",
                    font_size=theme.font(15),
                )
            )
            card.add_widget(
                WrappedLabel(
                    text=f"{str(record.get('created_at', ''))[:19].replace('T', ' ')} · "
                    f"[color=#{'%02X%02X%02X' % (int(color[0]*255), int(color[1]*255), int(color[2]*255))}]"
                    f"{esc(decision)}[/color]",
                    color=theme.MUTED,
                    font_size=theme.font(12),
                )
            )
            actions = GridLayout(cols=2, spacing=dp(8), size_hint_y=None, height=dp(42))
            view = GhostButton(text="Voir")
            delete = DangerButton(text="Supprimer")
            view.bind(on_release=lambda _b, r=record: self.view(r))
            delete.bind(on_release=lambda _b, r=record: self.delete(r))
            actions.add_widget(view)
            actions.add_widget(delete)
            card.add_widget(actions)
            self.list_box.add_widget(card)

    def view(self, record) -> None:
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        scroll = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        scroll.bind(minimum_height=scroll.setter("height"))
        image_path = record.get("image_path")
        if image_path and os.path.isfile(image_path):
            image = Image(source=image_path, fit_mode="contain",
                          size_hint_y=None, height=dp(200))
            scroll.add_widget(image)
        payload = record.get("payload") or {}
        text = payload.get("explanation") or record.get("explanation") or "Aucune explication."
        scroll.add_widget(
            WrappedLabel(
                text=esc(
                    f"Décision : {record.get('decision')}\n"
                    f"Direction : {record.get('direction')}\n"
                    f"Entrée : {record.get('entry_low')} – {record.get('entry_high')}\n"
                    f"Stop Loss : {record.get('stop_loss')}\n"
                    f"TP1/TP2/TP3 : {record.get('tp1')} / {record.get('tp2')} / {record.get('tp3')}\n"
                    f"R:R : {record.get('risk_reward')}\n\n{text}"
                ),
                font_size=theme.font(12),
            )
        )
        view = ScrollView()
        view.add_widget(scroll)
        content.add_widget(view)
        close = PrimaryButton(text="Fermer", size_hint_y=None, height=dp(44))
        content.add_widget(close)
        popup = _popup("Détail de l'analyse", content)
        close.bind(on_release=lambda *_a: popup.dismiss())
        popup.open()

    def delete(self, record) -> None:
        def do_delete():
            self.app.db.delete_analysis(int(record["id"]))
            self.app.notify("Analyse supprimée.")
            self.refresh()

        _confirm("Supprimer cette analyse ?", do_delete)

    def clear_all(self) -> None:
        def do_clear():
            self.app.db.clear_analyses()
            self.app.notify("Historique effacé.")
            self.refresh()

        _confirm("Effacer tout l'historique des analyses ?", do_clear)


class SettingsScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.body = ScrollBody()
        self.add_widget(self.body)
        self._build()

    def _build(self) -> None:
        box = self.body.box
        box.add_widget(title("Paramètres"))
        box.add_widget(
            subtitle(
                "La clé API n'est jamais incluse dans l'APK. En mode backend, elle reste sur le serveur."
            )
        )

        mode_card = Card()
        mode_card.add_widget(section("Mode d'IA"))
        self.mode_spinner = DarkSpinner(
            values=["Direct (clé locale)", "Backend sécurisé"],
            text="Backend sécurisé"
            if self.app.settings.get("ai_mode") == "backend"
            else "Direct (clé locale)",
        )
        mode_card.add_widget(self.mode_spinner)
        box.add_widget(mode_card)

        direct = Card()
        direct.add_widget(section("Accès direct (OpenAI compatible)"))
        self.base_url_input = Input(
            text=str(self.app.settings.get("api_base_url", "https://api.openai.com/v1"))
        )
        self.model_input = Input(text=str(self.app.settings.get("api_model", "gpt-4o-mini")))
        self.api_key_input = Input(
            hint_text="Clé API (laisser vide pour conserver)", password=True
        )
        for label_text, widget in [
            ("URL de base (HTTPS)", self.base_url_input),
            ("Modèle vision", self.model_input),
            ("Clé API", self.api_key_input),
        ]:
            direct.add_widget(WrappedLabel(text=label_text, color=theme.MUTED, font_size=theme.font(12)))
            direct.add_widget(widget)
        box.add_widget(direct)

        backend = Card()
        backend.add_widget(section("Backend sécurisé"))
        self.backend_url_input = Input(
            text=str(self.app.settings.get("backend_url", "")),
            hint_text="https://votre-backend.example.com",
        )
        self.backend_token_input = Input(
            hint_text="Jeton backend (laisser vide pour conserver)", password=True
        )
        for label_text, widget in [
            ("URL du backend (HTTPS)", self.backend_url_input),
            ("Jeton d'accès backend", self.backend_token_input),
        ]:
            backend.add_widget(WrappedLabel(text=label_text, color=theme.MUTED, font_size=theme.font(12)))
            backend.add_widget(widget)
        box.add_widget(backend)

        prefs = Card()
        prefs.add_widget(section("Préférences"))
        self.default_risk_input = Input(text=str(self.app.settings.get("default_risk_pct", 0.5)))
        self.default_balance_input = Input(text=str(self.app.settings.get("account_balance", 1000)))
        self.default_currency_spinner = DarkSpinner(
            values=risk.ACCOUNT_CURRENCIES,
            text=str(self.app.settings.get("account_currency", "USD")),
        )
        for label_text, widget in [
            ("Risque par défaut (%)", self.default_risk_input),
            ("Solde par défaut", self.default_balance_input),
            ("Devise du compte", self.default_currency_spinner),
        ]:
            prefs.add_widget(WrappedLabel(text=label_text, color=theme.MUTED, font_size=theme.font(12)))
            prefs.add_widget(widget)
        box.add_widget(prefs)

        save = PrimaryButton(text="Enregistrer les paramètres")
        save.bind(on_release=lambda *_a: self.save())
        box.add_widget(save)

        test = GhostButton(text="Tester la connexion IA")
        test.bind(on_release=lambda *_a: self.test_connection())
        box.add_widget(test)

        self.status = WrappedLabel(text="", color=theme.MUTED)
        box.add_widget(self.status)

        security = Card()
        security.add_widget(section("Sécurité"))
        security.add_widget(
            WrappedLabel(
                text=esc(
                    "• Aucune clé n'est codée en dur dans l'APK.\n"
                    "• Aucun identifiant de compte de trading n'est demandé ni stocké.\n"
                    "• Aucune transaction automatique n'est possible.\n"
                    "• Les captures ne sont envoyées qu'après votre action sur « Analyser ».\n"
                    "• Utilisez HTTPS et un backend pour garder la clé hors du téléphone."
                ),
                color=theme.MUTED,
                font_size=theme.font(12),
            )
        )
        box.add_widget(security)

        clear_keys = DangerButton(text="Effacer les clés enregistrées")
        clear_keys.bind(on_release=lambda *_a: self.clear_keys())
        box.add_widget(clear_keys)

    def save(self) -> None:
        mode = "backend" if self.mode_spinner.text.startswith("Backend") else "direct"
        try:
            risk_pct = float(self.default_risk_input.text.replace(",", "."))
            balance = float(self.default_balance_input.text.replace(",", "."))
        except ValueError:
            self.app.notify("Risque ou solde invalide.")
            return
        if risk_pct <= 0 or balance <= 0:
            self.app.notify("Risque et solde doivent être positifs.")
            return

        self.app.settings.update(
            {
                "ai_mode": mode,
                "api_base_url": self.base_url_input.text.strip(),
                "api_model": self.model_input.text.strip(),
                "backend_url": self.backend_url_input.text.strip(),
                "default_risk_pct": risk_pct,
                "account_balance": balance,
                "account_currency": self.default_currency_spinner.text,
            }
        )
        if self.api_key_input.text.strip():
            self.app.settings.set_api_key(self.api_key_input.text.strip())
            self.api_key_input.text = ""
        if self.backend_token_input.text.strip():
            self.app.settings.set_backend_token(self.backend_token_input.text.strip())
            self.backend_token_input.text = ""
        self.app.settings.save()
        self.status.text = "Paramètres enregistrés."
        self.app.notify("Paramètres enregistrés.")
        self.app.refresh_dashboard()

    def test_connection(self) -> None:
        self.status.text = "Test de connexion..."

        def work():
            return ai_engine.test_connection(self.app.ai_config())

        def success(message):
            self.status.text = message
            self.app.notify(message)

        def failure(error):
            self.status.text = f"Échec : {error}"
            self.app.notify(f"Échec du test : {error}")

        self.app.run_async(work, success, failure)

    def clear_keys(self) -> None:
        self.app.settings.clear_secrets()
        self.app.notify("Clés API et jeton backend effacés.")


SCREEN_CLASSES = {
    "dashboard": DashboardScreen,
    "analyze": AnalyzeScreen,
    "pdf": PdfScreen,
    "chat": ChatScreen,
    "strategies": StrategiesScreen,
    "risk": RiskScreen,
    "history": HistoryScreen,
    "settings": SettingsScreen,
}

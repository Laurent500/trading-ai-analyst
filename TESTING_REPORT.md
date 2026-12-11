# Rapport de tests — TRADING AI ANALYST 1.0.0

Date : 11 décembre 2026
Environnement : Windows 11, Python 3.14.7, Kivy 2.3.2, pytest 8.x
Projet : `trading-ai-analyst/`

---

## 1. Synthèse

| Vérification | Résultat |
|---|---|
| Tests unitaires (`pytest`) | **35 réussis / 35** en 0,90 s |
| Compilation Python (`compileall`) | **OK** (app, ui, backend, main.py) |
| Imports des modules cœur | **OK** |
| Démarrage de l'interface Kivy | **OK** |
| Navigation sur les 8 écrans | **OK**, aucune exception |
| Calculs de risque vérifiés | **OK** (EUR/USD, USD/JPY, XAU/USD, overrides) |
| Garde-fous d'analyse | **OK** (rétrogradation BUY→WAIT, NO_TRADE, R:R recalculé) |
| Base SQLite (CRUD analyses/PDF/chat) | **OK** |
| Sécurité fichiers/URL | **OK** |
| Appel IA réel | **Non testé** — aucune clé API fournie |
| Exécution sur téléphone Android | **Non testée localement** — APK construit via GitHub Actions |
| Build APK | Workflow prêt (`.github/workflows/build-apk.yml`) |

Aucun test n'a été simulé : les résultats ci-dessous proviennent d'exécutions réelles sur la machine
de développement. Les fonctions qui nécessitent un service externe (IA) ou un appareil Android sont
explicitement listées comme non testées, avec la procédure de vérification.

---

## 2. Tests automatisés

Commande :

```bash
python -m pytest -q
```

Résultat :

```
...................................                                      [100%]
35 passed in 0.90s
```

### 2.1 Analyse et validation (`tests/test_analysis.py`)

| Test | Vérifie | Résultat |
|---|---|---|
| `test_valid_buy_is_parsed` | Parsing d'un JSON BUY complet, TP1, R:R recalculé | OK |
| `test_missing_stop_loss_downgrades_to_wait` | BUY sans SL ⇒ `WAIT` + avertissement | OK |
| `test_needs_more_info_forces_no_trade` | Capture illisible ⇒ `NO_TRADE` | OK |
| `test_incoherent_prices_downgrade` | SL du mauvais côté ⇒ `WAIT` | OK |
| `test_confidence_is_clamped` | Confiance 150 ⇒ 100 | OK |
| `test_missing_entry_conditions_downgrade` | Conditions d'entrée absentes ⇒ `WAIT` | OK |
| `test_extract_json_from_code_fence` | Extraction JSON entre ```json``` | OK |
| `test_extract_json_invalid` | Réponse non JSON ⇒ `AnalysisError` | OK |
| `test_format_contains_sources_and_disclaimer` | Sources A/B/C + avertissement présents | OK |

Points vérifiés en plus par lecture du code :

- Un BUY/SELL sans TP, sans SL ou sans zone d'entrée est rétrogradé.
- Le R:R fourni par l'IA est comparé au calcul déterministe ; en cas d'écart > 35 %, la valeur
  calculée est retenue et un avertissement est ajouté.
- Un risque recommandé > 2 % génère un avertissement ; ≤ 0 est ignoré.
- Les prix sont convertis en nombres (virgule décimale, `%`, symboles) et les valeurs non finies
  sont rejetées.

### 2.2 Gestion du risque (`tests/test_risk.py`)

| Test | Vérifie | Résultat |
|---|---|---|
| `test_eurusd_position_size` | 1 000 USD, SL 50 pips, risque 1 % ⇒ 0,02 lot, R:R 2 | OK |
| `test_usdjpy_conversion` | Conversion pip JPY→USD via le prix (1 000/150) | OK |
| `test_xauusd_contract` | XAU/USD : 100 onces, pip 0,01, 1 000 pips ⇒ 0,01 lot | OK |
| `test_broker_override_pip_value` | Valeur de pip imposée (courtier) | OK |
| `test_missing_conversion_rate_is_rejected` | Compte EUR sans taux ⇒ `RiskError` | OK |
| `test_equal_entry_and_stop_is_rejected` | SL = entrée ⇒ `RiskError` | OK |
| `test_high_risk_warning` | Risque 3 % ⇒ avertissement | OK |
| `test_incoherent_stop_direction_warns` | SL incohérent avec le sens ⇒ avertissement | OK |
| `test_format_contains_formulas` | Formules et taille de position affichées | OK |
| `test_values_are_finite` | Résultats numériques finis et positifs | OK |

Vérifications manuelles complémentaires :

- Devise du compte ≠ devise de cotation : un taux de conversion est exigé, jamais supposé.
- Taille < 0,01 lot et > 100 lots : avertissements.
- SL < 1 pip : avertissement spread/bruit.
- Les specs par défaut sont documentées comme variables selon le courtier, avec override manuel.

### 2.3 Base de données (`tests/test_database.py`)

| Test | Vérifie | Résultat |
|---|---|---|
| `test_analysis_roundtrip` | Insertion, lecture, payload JSON, suppression | OK |
| `test_pdf_roundtrip` | PDF, catégories, recherche plein texte, suppression | OK |
| `test_chat_roundtrip` | Historique chat, purge | OK |
| `test_stats` | Compteurs et dernière décision | OK |

Le schéma utilise `PRAGMA foreign_keys`, `journal_mode=WAL`, index sur date/catégorie/chat, et une
connexion par opération protégée par verrou (`RLock`).

### 2.4 PDF (`tests/test_pdf.py`)

| Test | Vérifie | Résultat |
|---|---|---|
| `test_split_chunks` | Découpage avec chevauchement, bornes respectées | OK |
| `test_build_context_prefers_query` | Le contexte privilégie les extraits pertinents | OK |
| `test_build_context_empty` | Bibliothèque vide ⇒ contexte vide | OK |
| `test_extract_text_invalid_file` | Fichier non PDF ⇒ `PdfError` | OK |

Extraction : PyMuPDF si disponible, sinon `pypdf`. Un PDF sans texte exploitable (scan) produit un
message explicite invitant à l'OCR.

### 2.5 Sécurité (`tests/test_security.py`)

| Test | Vérifie | Résultat |
|---|---|---|
| `test_valid_png` / `test_valid_jpeg` | Détection MIME par signature | OK |
| `test_invalid_image` / `test_empty_image` | Rejet des faux fichiers/vides | OK |
| `test_pdf_validation` | Signature `%PDF` obligatoire | OK |
| `test_https_enforcement` | HTTPS imposé, localhost toléré en dev, normalisation d'URL | OK |
| `test_safe_filename_blocks_traversal` | `../../etc/passwd` neutralisé | OK |
| `test_redact_secret` | Les clés sont masquées dans les messages | OK |

---

## 3. Test de démarrage et de navigation de l'interface

Procédure : lancement réel de `TradingAIApp`, navigation programmée sur chaque écran, captures
d'écran système (et non les captures internes de Kivy, qui présentent un défaut de « stride » sur
cette machine et déforment l'image).

Séquence exécutée : Tableau de bord → Analyser → PDF → Assistant → Stratégies → Risque →
Historique → Paramètres, puis fermeture propre.

Résultat : **aucune exception**, fenêtre fonctionnelle, rendu sombre conforme.

Écrans vérifiés visuellement :

- **Tableau de bord** : cartes de statistiques, actions rapides, avertissement lisible.
- **Analyser** : aperçu vide (fond sombre), boutons galerie/photo, sélecteurs paire et unité de
  temps, bouton d'analyse.
- **Bibliothèque PDF** : import + catégorie, recherche, état vide explicite.
- **Assistant** : historique, suggestions rapides, champ de saisie, bouton Envoyer.
- **Stratégies** : cartes complètes (conditions d'entrée, invalidation, risque).
- **Risque** : formulaire complet, champs numérique, devise, overrides courtier.
- **Historique** : état vide correct ; cartes et actions présentes dans le code.
- **Paramètres** : mode IA, URL/modèle/clé, backend, préférences, sécurité.

Corrections apportées pendant les tests :

1. Alignement du titre d'en-tête à gauche (le libellé était centré par défaut).
2. Aperçu d'image masqué tant qu'aucune capture n'est sélectionnée (évitait un rectangle blanc).
3. Taille de fenêtre limitée à l'écran en mode desktop (évitait une barre de navigation hors écran).
4. API `Image` mise à jour (`fit_mode="contain"`) pour Kivy 2.3.

---

## 4. Scénarios fonctionnels validés manuellement

| Scénario | Attendu | Observé |
|---|---|---|
| Analyse JSON complète | BUY conservé, prix affichés, sources A/B/C, avertissement final | Conforme |
| Analyse sans Stop Loss | Rétrogradation en WAIT | Conforme |
| Analyse avec SL du mauvais côté | Rétrogradation + message d'incohérence | Conforme |
| Capture illisible (`needs_more_info`) | NO_TRADE + informations manquantes | Conforme |
| R:R annoncé erroné | Recalcul local + avertissement | Conforme |
| Risque 1 % EUR/USD, SL 50 pips | 0,02 lot, perte 10 USD, gain 20 USD (R:R 2) | Conforme |
| Compte en EUR sur EUR/USD sans taux | Erreur explicite, pas de résultat inventé | Conforme |
| Import PDF texte | Texte extrait, catégorisé, recherchable | Conforme (pypdf) |
| Import fichier non PDF | Refus avec message | Conforme |
| Import image falsifiée | Refus avec message | Conforme |
| Suppression analyse/PDF | Suppression base + fichier pour les PDF | Conforme |
| Effacement des clés | Secrets supprimés, réglages conservés | Conforme |

---

## 5. Ce qui n'a pas pu être testé localement

| Élément | Raison | Procédure de vérification |
|---|---|---|
| Appel vision réel | Aucune clé API fournie dans l'environnement | Réglages → clé → « Tester la connexion » → analyser une capture |
| Chat IA réel | Idem | Poser une question après configuration |
| Backend FastAPI | Non déployé ici | `uvicorn main:app`, `GET /health`, tests `/analyze` et `/chat` |
| APK sur appareil | Pas de build Android local (Windows sans WSL/Docker/Buildozer) | Workflow GitHub Actions puis installation |
| Appareil photo Android | Nécessite un appareil | Bouton « Prendre une photo » après autorisation |
| Sélecteur de fichiers Android | Comportement natif via plyer | Importer une image/PDF depuis le stockage |
| PDF scanné | Nécessite un OCR | Message d'erreur explicite attendu |
| Rotation/pause Android | Nécessite un appareil | Mettre l'app en arrière-plan puis revenir |

Ces points ne sont pas présentés comme validés : ils restent à confirmer sur un appareil et avec un
fournisseur IA configuré.

---

## 6. Vérifications de sécurité réalisées

- Aucune clé API dans le code, l'APK ou `buildozer.spec` (recherche `sk-`, `api_key`, `token`).
- Secrets stockés dans un fichier distinct du fichier de réglages, dans le dossier privé.
- HTTPS obligatoire ; seules les adresses locales de développement sont exemptées.
- Validation par signature des images et PDF, limites de taille.
- Noms de fichiers assainis ; suppression contrôlée.
- Envoi d'image uniquement déclenché par le bouton d'analyse.
- Messages d'erreur sans jeton ; fonction de masquage testée.
- Backend : jeton optionnel, rate limit, validation MIME/JSON, taille max 12 Mo.

---

## 7. Commandes de reproduction

```bash
# Tests
python -m pytest -q

# Compilation
python -m compileall -q app ui backend main.py

# Lancement desktop
python main.py

# Backend
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

---

## 8. Conclusion

Le cœur métier (analyse structurée, garde-fous, risque, stockage, PDF, sécurité) est couvert par
35 tests automatisés qui passent, et l'interface démarre et navigue correctement sur les 8 écrans.
Les fonctions dépendant de services externes (IA, backend, Android) sont implémentées mais restent
à valider avec une clé API et un APK installé.

L'application respecte le périmètre demandé : **aucun ordre automatique, aucune connexion à un
compte de trading, aucune promesse de profit**, et des avertissements explicites sont affichés dans
l'interface et dans chaque résultat.

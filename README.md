# TRADING AI ANALYST

Application Android (Kivy / Python) d'**analyse technique assistée par IA** pour le Forex et l'or.
Elle lit une capture d'écran de graphique, propose un scénario structuré (tendance, niveaux,
entrée, Stop Loss, Take Profits, R:R, confiance) et explique sa décision en français.

> **Ce que l'application ne fait pas :** aucun ordre automatique, aucune connexion à un compte
> de trading, aucune promesse de profit. C'est un outil d'aide à la décision : vous restez seul
> responsable de vos trades.

---

## Sommaire

1. [Fonctionnalités](#fonctionnalités)
2. [Structure du projet](#structure-du-projet)
3. [Installation rapide (PC)](#installation-rapide-pc)
4. [Configuration de l'IA](#configuration-de-lia)
5. [Backend sécurisé (optionnel, recommandé)](#backend-sécurisé-optionnel-recommandé)
6. [Construire l'APK Android](#construire-lapk-android)
7. [Tests](#tests)
8. [Sécurité](#sécurité)
9. [Limites connues](#limites-connues)
10. [Dépannage](#dépannage)

---

## Fonctionnalités

| Écran | Contenu |
|---|---|
| **Tableau de bord** | Nombre d'analyses, PDF, dernière décision, actions rapides, avertissement. |
| **Analyser un graphique** | Import galerie/fichier ou appareil photo, aperçu, choix paire + unité de temps, analyse IA, résultat complet. |
| **Bibliothèque PDF** | Import, extraction de texte, catégories, recherche, lecture, suppression. Le contenu sert de **source B** à l'IA. |
| **Assistant IA** | Chat pédagogique : explique un signal, un Stop Loss, un support/résistance, en français ou en malgache. Distingue sources A/B/C. |
| **Stratégies** | 5 modèles éducatifs : tendance EMA, breakout/retest, supply & demand, retournement S/R, pullback. |
| **Gestion du risque** | Calcul déterministe : risque monétaire, distance SL en pips, valeur du pip, taille de position, R:R, perte/gain potentiels, formules affichées, avertissements. |
| **Historique** | Analyses enregistrées localement (date, paire, unité de temps, capture, décision, prix, explication), consultation et suppression. |
| **Paramètres** | Mode IA (clé locale ou backend), URL/modèle/clé, préférences de risque, test de connexion, effacement des clés. |

Paires disponibles : EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CHF, USD/CAD, XAU/USD.
Unités de temps : M1, M5, M15, M30, H1, H4, D1, W1.

### Règles imposées à l'IA

- Ne jamais inventer un prix, un niveau ou une valeur d'indicateur absent de la capture.
- Si la capture est illisible : `NO_TRADE` + `needs_more_info` + liste des informations manquantes.
- Distinguer systématiquement :
  - **A** connaissances générales de trading,
  - **B** extraits des PDF de l'utilisateur,
  - **C** analyse de la capture.
- Fournir les conditions d'entrée et d'invalidation.
- Le code applique ensuite des contrôles **déterministes** : un BUY/SELL sans SL, sans TP, avec des
  prix incohérents ou sans conditions d'entrée/invalidation est rétrogradé en `WAIT`/`NO_TRADE`.
  Le R:R est recalculé localement.

---

## Structure du projet

```
trading-ai-analyst/
├── main.py                  # Point d'entrée Kivy (navigation, threads, config)
├── app/
│   ├── analysis.py          # Schéma JSON, validation, formatage FR, prompts
│   ├── ai_engine.py         # Appels vision/chat OpenAI-compatible ou backend
│   ├── config.py            # Chemins privés, Settings, stockage séparé des secrets
│   ├── database.py          # SQLite : analyses, PDF, chat, réglages
│   ├── pdf_library.py       # Import PDF, extraction (PyMuPDF/pypdf), recherche, contexte
│   ├── risk.py              # Calculateur de position et specs instruments
│   ├── security.py          # Validation images/PDF, HTTPS, noms sûrs, redaction
│   └── strategies.py        # Bibliothèque de stratégies éducatives
├── ui/
│   ├── theme.py             # Palette sombre professionnelle
│   ├── widgets.py           # Cartes, boutons, champs, indicateur de chargement
│   └── screens.py           # Les 8 écrans
├── backend/
│   ├── main.py              # Proxy FastAPI (la clé reste sur le serveur)
│   ├── requirements.txt
│   └── .env.example
├── tests/                   # 35 tests pytest (analyse, risque, DB, PDF, sécurité)
├── assets/icon.png          # Icône de l'application
├── buildozer.spec           # Configuration APK
├── .github/workflows/build-apk.yml
├── requirements.txt         # Dépendances application
├── requirements-dev.txt     # Dépendances de test
├── TESTING_REPORT.md        # Rapport de tests détaillé
└── README.md
```

---

## Installation rapide (PC)

Prérequis : Python 3.10 – 3.12 recommandé pour Kivy (3.13/3.14 peut fonctionner selon les wheels).

```bash
cd trading-ai-analyst
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

Sous Windows, si Kivy ne trouve pas de wheel pour votre version de Python, utilisez Python 3.12
ou installez les dépendances officielles :

```bash
pip install kivy[base] kivy_deps.sdl2 kivy_deps.glew kivy_deps.angle
```

Les données (base SQLite, captures importées, PDF, secrets) sont stockées dans un dossier privé :

- Android : dossier privé de l'application.
- Windows : `%APPDATA%\TradingAIAnalyst` (ou `TRADING_AI_DATA_DIR` si défini).
- Linux/macOS : `~/.local/share/TradingAIAnalyst` (ou `~/.trading_ai_analyst`).

Variable utile pour les tests : `TRADING_AI_DATA_DIR=C:\chemin\isolé`.

---

## Configuration de l'IA

L'application utilise une API **compatible OpenAI** avec vision.

### Mode 1 — Direct (clé sur le téléphone)

1. Ouvrir **Réglages → Mode d'IA → Direct (clé locale)**.
2. Renseigner :
   - **URL de base** : `https://api.openai.com/v1` (ou tout fournisseur compatible, HTTPS obligatoire).
   - **Modèle vision** : `gpt-4o-mini` par défaut (ou `gpt-4o`, `gpt-4.1-mini`, etc. selon le fournisseur).
   - **Clé API** : votre clé.
3. Enregistrer, puis **Tester la connexion IA**.

La clé est écrite dans un fichier de secrets séparé, dans le dossier privé de l'application.
Elle n'est **jamais** incluse dans l'APK ni dans le code source. Sur un téléphone non rooté, ce
fichier n'est pas lisible par les autres applications, mais un appareil rooté ou compromis peut y
accéder : pour une sécurité maximale, utilisez le backend.

### Mode 2 — Backend sécurisé (recommandé)

La clé reste sur le serveur ; l'application ne connaît que l'URL du backend et éventuellement un
jeton. Voir la section suivante.

### Fournisseurs compatibles

Tout service exposant `POST /chat/completions` avec le format OpenAI et le support des images
(`image_url` en base64) fonctionne : OpenAI, Azure OpenAI (URL adaptée), OpenRouter, Groq (selon
modèle vision), Mistral, etc. Utilisez **HTTPS** ; seuls `localhost`/`127.0.0.1`/`10.0.2.2` sont
tolérés en HTTP pour le développement.

---

## Backend sécurisé (optionnel, recommandé)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt

copy .env.example .env        # Windows
# cp .env.example .env        # Linux/macOS
```

Renseignez `.env` :

```env
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
BACKEND_TOKEN=un-jeton-long-et-aleatoire
PORT=8000
```

Lancement :

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
# ou
python main.py
```

Endpoints :

- `GET /health` : état du service.
- `POST /analyze` : `{pair, timeframe, pdf_context, mime, image_base64}` → `{content}` (JSON du modèle).
- `POST /chat` : `{messages}` → `{content}`.

Sécurité incluse : vérification du jeton `BACKEND_TOKEN`, limitation de débit (20 req/min/IP),
validation MIME et taille d'image (12 Mo), en-têtes CORS, HTTPS exigé côté fournisseur.

Déploiement : Render, Railway, Fly.io, VPS avec reverse proxy TLS (Caddy/Nginx). Ne déployez jamais
le backend en HTTP public. Dans l'application : **Mode d'IA → Backend sécurisé**, renseignez l'URL
HTTPS et le jeton.

---

## Construire l'APK Android

### Option A — GitHub Actions (recommandé, sans Linux local)

Le workflow `.github/workflows/build-apk.yml` construit un APK debug à chaque push sur `main` ou
manuellement (**Actions → Build Android APK → Run workflow**).

1. Pousser le projet sur un dépôt GitHub.
2. Ouvrir l'onglet **Actions**, lancer le workflow.
3. Télécharger l'artefact `TradingAIAnalyst-debug` (contient l'APK).

L'APK est un **debug APK** : installation directe, sans Play Store. Il cible l'architecture
**arm64-v8a** (téléphones Android 64 bits récents). Pour ajouter les anciens appareils 32 bits,
modifiez `android.archs` dans `buildozer.spec` en `arm64-v8a, armeabi-v7a` (build plus long).
Pour publier, créez un keystore et un build release (voir Buildozer).

### Option B — Buildozer local (Linux ou WSL2)

```bash
sudo apt update
sudo apt install -y git zip unzip openjdk-17-jdk python3-pip autoconf libtool \
  pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev libtinfo6 cmake \
  libffi-dev libssl-dev
pip install --user buildozer cython
buildozer android debug
```

L'APK apparaît dans `bin/`.

### Installation sur le téléphone

1. Copier l'APK sur l'appareil (câble, cloud, e-mail).
2. Autoriser l'installation d'applications de sources inconnues pour le gestionnaire de fichiers.
3. Ouvrir l'APK et installer.
4. Au premier lancement : accorder l'accès aux photos et, si utilisé, à l'appareil photo.

L'application demande l'autorisation d'envoyer la capture **au moment où vous appuyez sur
« Lancer l'analyse IA »** ; aucune capture n'est transmise en arrière-plan.

---

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

Résultat attendu : **35 tests passent** (analyse/validation, risque, base de données, PDF, sécurité).

Détails, captures d'écran et limites : voir [`TESTING_REPORT.md`](TESTING_REPORT.md).

---

## Sécurité

- Aucune clé API codée en dur dans l'APK ni dans le dépôt.
- Aucun identifiant de compte de trading demandé ou stocké.
- Aucune exécution d'ordre : l'application ne peut pas trader.
- HTTPS obligatoire pour les services distants (exception locale pour le développement).
- Validation des images (signature PNG/JPEG/WebP, taille) et des PDF (signature `%PDF`, taille).
- Noms de fichiers assainis, stockage dans des dossiers privés, protection contre les traversées.
- Envoi de capture uniquement après action explicite de l'utilisateur.
- Erreurs réseau/API traduites en messages compréhensibles, sans fuite de secrets.
- Backend : jeton, limitation de débit, validation MIME, taille limitée.

Limite honnête : une clé stockée sur le téléphone reste moins protégée qu'un backend. Utilisez le
mode backend si la confidentialité de la clé est critique.

---

## Limites connues

- L'analyse dépend de la **qualité de la capture** : prix illisibles ⇒ demande de capture plus claire.
- Aucune donnée de marché en temps réel n'est interrogée : les niveaux sont ceux visibles sur l'image.
- Les spécifications de contrat (taille de lot, valeur du pip) **varient selon le courtier** :
  l'écran Risque permet de les remplacer manuellement.
- Le calcul de position ne inclut ni spread, ni commission, ni swap.
- L'IA peut se tromper : l'application applique des garde-fous, mais ne garantit aucun résultat.
- L'extraction PDF fonctionne sur les PDF **textuels** ; les scans nécessitent un OCR externe.
- L'APK de ce dépôt est un build **debug**.

---

## Dépannage

| Problème | Solution |
|---|---|
| `ModuleNotFoundError: kivy` | `pip install -r requirements.txt` dans le bon environnement. |
| Kivy ne s'installe pas (Python 3.13/3.14) | Utiliser Python 3.12 ou installer `kivy[base]` + `kivy_deps.*`. |
| « Aucune clé API configurée » | Réglages → clé API ou backend, puis enregistrer. |
| HTTP 401 | Clé invalide/expirée ; vérifier le fournisseur. |
| HTTP 404 | URL de base ou nom de modèle incorrect (l'URL doit finir par `/v1` en général). |
| HTTP 429 | Quota/limite de débit : réessayer plus tard. |
| « Impossible d'extraire le texte » | PDF scanné/protégé : utiliser un PDF textuel ou un OCR. |
| APK : « App not installed » | Désinstaller une ancienne version, vérifier l'espace libre et l'architecture (arm64). |
| Le build Actions échoue | Consulter les logs ; le premier build télécharge le SDK/NDK (10–30 min). |

---

## Avertissement

Le trading sur marge comporte un risque élevé de perte. Les analyses produites sont des hypothèses
techniques, pas des conseils financiers personnalisés. Ne risquez jamais un capital que vous ne
pouvez pas perdre. Vérifiez chaque information et chaque spécification de courtier avant d'agir.

---

Version 1.0.0 — Python / Kivy / SQLite / FastAPI (optionnel).

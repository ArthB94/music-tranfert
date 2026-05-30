"""
setup_windows.py — Génère browser.json automatiquement via Playwright (Windows natif).

Flow :
  1. Ouvre Chrome en mode visible
  2. Navigue vers music.youtube.com
  3. Attend que tu te connectes à ton compte Google
  4. Intercepte automatiquement les headers authentifiés
  5. Génère browser.json dans data/input/
  6. Ferme le navigateur
"""

import json
import sys
import time
import logging
from pathlib import Path
from playwright.sync_api import sync_playwright, Request

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)

# Chemin de sortie relatif au script
OUTPUT_PATH = Path(__file__).parent / "data" / "input" / "browser.json"

# Headers nécessaires à ytmusicapi
REQUIRED_HEADERS = {
    "accept",
    "accept-encoding",
    "accept-language",
    "authorization",
    "cookie",
    "user-agent",
    "x-goog-authuser",
    "x-goog-visitor-id",
    "x-origin",
    "x-youtube-client-name",
    "x-youtube-client-version",
}

captured_headers: dict = {}


def on_request(request: Request) -> None:
    """Intercepte les requêtes vers l'API interne YouTube Music."""
    global captured_headers

    if "youtubei/v1" not in request.url:
        return

    headers = request.all_headers()

    if "authorization" not in headers or "cookie" not in headers:
        return

    filtered = {k: v for k, v in headers.items() if k in REQUIRED_HEADERS}

    if len(filtered) >= 5 and filtered != captured_headers:
        captured_headers = filtered
        log.info("✅ Headers authentifiés capturés !")


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    log.info("=" * 55)
    log.info("  SETUP — Génération automatique du browser.json")
    log.info("=" * 55)

    with sync_playwright() as p:
        log.info("Lancement de Chrome...")
        browser = p.chromium.launch(
            headless=False,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--start-maximized",
            ],
        )

        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport=None,  # Utilise la taille maximisée
            locale="fr-FR",
        )

        page = context.new_page()
        page.on("request", on_request)

        log.info("Ouverture de YouTube Music...")
        page.goto("https://music.youtube.com", wait_until="domcontentloaded")

        log.info("-" * 55)
        log.info("👉 Connecte-toi à ton compte Google dans la fenêtre Chrome.")
        log.info("   Le script détectera automatiquement ta connexion.")
        log.info("   Ne ferme pas la fenêtre !")
        log.info("-" * 55)

        # Attente jusqu'à capture des headers (max 3 minutes)
        timeout = 180
        start = time.time()
        last_reload = start

        while not captured_headers:
            elapsed = time.time() - start

            if elapsed > timeout:
                log.error("Timeout : aucun header capturé après 3 minutes.")
                browser.close()
                sys.exit(1)

            # Recharge la page toutes les 15s pour déclencher des requêtes API
            if time.time() - last_reload >= 15:
                try:
                    page.reload(wait_until="domcontentloaded", timeout=8000)
                    last_reload = time.time()
                except Exception:
                    pass

            time.sleep(0.5)

        log.info("Fermeture du navigateur...")
        browser.close()

    # Nettoyage : supprime les clés parasites non standard
    clean_headers = {
        k: v for k, v in captured_headers.items()
        if not k.startswith("/") and k != "music.youtube.com"
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(clean_headers, f, indent=4, ensure_ascii=False)

    log.info("=" * 55)
    log.info(f"✅ browser.json généré → {OUTPUT_PATH}")
    log.info("   Lance maintenant l'import :")
    log.info("   docker compose run --rm importer")
    log.info("=" * 55)


if __name__ == "__main__":
    main()

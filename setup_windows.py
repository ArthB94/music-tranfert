import json
import logging
import sys
import time
from pathlib import Path

from playwright.sync_api import Request, sync_playwright

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)

OUTPUT_PATH = Path(__file__).parent / "data" / "input" / "browser.json"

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

TRIGGER_URLS = [
    "https://music.youtube.com",
    "https://music.youtube.com/library/songs",
    "https://music.youtube.com/explore",
]

captured_headers: dict = {}


def on_request(request: Request) -> None:
    global captured_headers

    if "youtubei/v1" not in request.url:
        return

    try:
        headers = request.all_headers()
    except Exception:
        return  # page/context fermé, on ignore proprement

    if "authorization" not in headers or "cookie" not in headers:
        return

    filtered = {k: v for k, v in headers.items() if k in REQUIRED_HEADERS}
    if len(filtered) >= 5 and filtered != captured_headers:
        captured_headers = filtered
        captured_headers["accept-encoding"] = "gzip, deflate"
        log.info("✅ Headers authentifiés capturés !")


def is_logged_in(page) -> bool:
    """Détecte la connexion via les cookies présents."""
    try:
        cookies = page.context.cookies()
        cookie_names = {c["name"] for c in cookies}

        # Log tous les cookies Google/YouTube au premier appel
        google_cookies = {
            c["name"] for c in cookies if "google" in c.get("domain", "") or "youtube" in c.get("domain", "")
        }
        if google_cookies:
            log.debug(f"Cookies Google/YT détectés : {sorted(google_cookies)}")

        # Indices de connexion Google (l'un ou l'autre suffit)
        login_signals = {
            "SAPISID",
            "__Secure-3PAPISID",
            "HSID",
            "SSID",
            "SID",
            "__Secure-1PSID",
            "__Secure-3PSID",
        }
        found = cookie_names & login_signals
        if found:
            return True

        return False
    except Exception:
        return False


def wait_for_user_login(page) -> bool:
    timeout = 300
    start = time.time()
    last_cookie_log = 0

    log.info("=" * 55)
    log.info("👉 Connecte-toi à ton compte Google dans la fenêtre.")
    log.info("   Le script attend ta connexion avant de continuer.")
    log.info("=" * 55)

    while True:
        if time.time() - start > timeout:
            log.error("Timeout : pas de connexion détectée après 5 minutes.")
            # Dump les cookies présents pour debug
            try:
                cookies = page.context.cookies()
                names = sorted({c["name"] for c in cookies})
                log.error(f"Cookies présents au timeout : {names}")
            except Exception:
                pass
            return False

        # Log les cookies toutes les 15s pour aider au debug
        if time.time() - last_cookie_log >= 15:
            try:
                cookies = page.context.cookies()
                names = sorted({c["name"] for c in cookies})
                log.info(f"Cookies actuels ({len(names)}) : {names}")
                last_cookie_log = time.time()
            except Exception:
                pass

        if is_logged_in(page):
            log.info("✅ Connexion détectée !")
            return True

        time.sleep(1)


def trigger_api_calls(page) -> bool:
    log.info("-" * 55)
    log.info("🔄 Navigation pour capturer les headers...")
    log.info("-" * 55)

    timeout = 60
    start = time.time()

    # Une seule navigation suffit — les headers arrivent passivement
    try:
        page.goto("https://music.youtube.com/library/songs", wait_until="domcontentloaded", timeout=15_000)
    except Exception as e:
        log.warning(f"Navigation échouée : {e}")

    # Attente passive des headers
    while not captured_headers:
        if time.time() - start > timeout:
            log.error("Timeout : headers non capturés après 60s.")
            return False

        try:
            page.evaluate("window.scrollBy(0, 300)")
        except Exception:
            log.warning("Page fermée par l'utilisateur.")
            return False

        time.sleep(2)

    return True


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    log.info("=" * 55)
    log.info("  SETUP — Génération automatique du browser.json")
    log.info("=" * 55)

    with sync_playwright() as p:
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
            viewport=None,
            locale="fr-FR",
        )

        page = context.new_page()
        page.on("request", on_request)

        log.info("Ouverture de YouTube Music...")
        page.goto("https://music.youtube.com", wait_until="domcontentloaded")

        if not wait_for_user_login(page):
            browser.close()
            sys.exit(1)

        if not trigger_api_calls(page):
            try:
                browser.close()
            except Exception:
                pass
            sys.exit(1)

        try:
            browser.close()
        except Exception:
            pass

    clean_headers = {k: v for k, v in captured_headers.items() if not k.startswith("/") and k != "music.youtube.com"}

    missing = {"authorization", "cookie", "x-goog-visitor-id"} - clean_headers.keys()
    if missing:
        log.warning(f"⚠️  Headers incomplets, manquants : {missing}")

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(clean_headers, f, indent=4, ensure_ascii=False)

    log.info("=" * 55)
    log.info(f"✅ browser.json généré → {OUTPUT_PATH}")
    log.info(f"   Headers : {list(clean_headers.keys())}")
    log.info("   Lance maintenant : docker compose run --rm importer")
    log.info("=" * 55)


if __name__ == "__main__":
    main()

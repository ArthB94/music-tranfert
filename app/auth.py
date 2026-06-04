import functools
import json
import logging
import sys

import requests
from ytmusicapi import YTMusic

log = logging.getLogger(__name__)

_TOKEN_ERRORS = ("401", "Expecting value", "JSONDecodeError")


def _is_token_error(message: str) -> bool:
    return any(marker in message for marker in _TOKEN_ERRORS)


def _load_headers(browser_json_path: str) -> dict:
    try:
        with open(browser_json_path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        log.error(f"Impossible de lire {browser_json_path} : {e}")
        sys.exit(1)


def _assert_required_fields(headers: dict) -> None:
    if not headers.get("authorization") or not headers.get("cookie"):
        log.error("browser.json invalide : 'authorization' ou 'cookie' manquant.")
        log.error("Régénère le fichier avec setup_windows.bat")
        sys.exit(1)


def check_auth(browser_json_path: str) -> None:
    """
    Vérifie que le browser.json contient un token valide en faisant
    une requête légère à l'API YTMusic avant de commencer l'import.
    Arrête le script avec un message clair si le token est expiré.
    """
    headers = _load_headers(browser_json_path)
    _assert_required_fields(headers)

    log.info("Vérification du token d'authentification...")
    try:
        session = requests.Session()
        session.request = functools.partial(session.request, timeout=10)
        yt = YTMusic(browser_json_path, requests_session=session)
        yt.get_library_playlists(limit=1)
        log.info("✅ Token valide.")
    except Exception as e:
        err = str(e)
        log.error(f"Erreur brute : {type(e).__name__}: {err}")
        if _is_token_error(err):
            _log_expired_token_error()
        else:
            log.error(f"Erreur d'authentification inattendue : {type(e).__name__}: {e}")
        sys.exit(1)


def _log_expired_token_error() -> None:
    log.error("=" * 55)
    log.error("❌ TOKEN EXPIRÉ — Le browser.json n'est plus valide.")
    log.error("   Le token SAPISIDHASH expire après ~1 heure.")
    log.error("   → Relance setup_windows.bat pour en générer un nouveau,")
    log.error("     puis relance immédiatement l'import.")
    log.error("=" * 55)

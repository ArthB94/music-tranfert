import functools
import logging
import sys
import time
from pathlib import Path

import requests
from ytmusicapi import YTMusic

import auth
import cache as cache_module
import csv_loader
import playlist
import search
from config import (
    BROWSER_JSON,
    CSV_FILE,
    OUTPUT_DIR,
    PLAYLIST_NAME,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)


def _check_required_files() -> None:
    for filepath, label in [(CSV_FILE, "CSV"), (BROWSER_JSON, "browser.json")]:
        if not Path(filepath).exists():
            log.error(f"Fichier {label} introuvable : {filepath}")
            sys.exit(1)


def _build_yt_client() -> YTMusic:
    session = requests.Session()
    session.request = functools.partial(session.request, timeout=15)
    return YTMusic(BROWSER_JSON, requests_session=session)


def _collect_not_found(tracks: list[dict], results: dict[int, str | None]) -> list[str]:
    return [
        f"{t['title']} - {t['artist']}"
        for i, t in enumerate(tracks)
        if results.get(i) is None
    ]


def _write_not_found(labels: list[str]) -> None:
    path = Path(OUTPUT_DIR) / "non_trouves.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(labels))
    log.info(f"{len(labels)} titres non trouvés -> {path}")


def main() -> None:
    _check_required_files()
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

    auth.check_auth(BROWSER_JSON)

    log.info("Connexion à YouTube Music...")
    yt = _build_yt_client()

    log.info(f"Chargement du CSV : {CSV_FILE}")
    tracks = csv_loader.load(CSV_FILE)
    log.info(f"{len(tracks)} titres à importer")

    log.info("-" * 50)
    start = time.time()

    results = search.resolve_tracks(yt, tracks)

    not_found = _collect_not_found(tracks, results)
    found_ids = list(dict.fromkeys(v for v in results.values() if v))

    log.info(f"Recherche terminée : {len(found_ids)}/{len(tracks)} titres trouvés")
    log.info("-" * 50)

    log.info(f"Création de la playlist '{PLAYLIST_NAME}'...")
    playlist_id = playlist.create(yt, PLAYLIST_NAME)
    added = playlist.populate(yt, playlist_id, found_ids)

    log.info("-" * 50)
    log.info(f"Terminé en {time.time() - start:.1f}s — {added}/{len(found_ids)} titres ajoutés.")

    if not_found:
        _write_not_found(not_found)

    log.info(f"Playlist : https://music.youtube.com/playlist?list={playlist_id}")


if __name__ == "__main__":
    main()

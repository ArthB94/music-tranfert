import functools
import logging
import sys
import time
from pathlib import Path

import requests
from ytmusicapi import YTMusic

import auth
import csv_loader
import favorites
import playlist
import search
from config import (
    BROWSER_JSON,
    CSV_FILE,
    OUTPUT_DIR,
    TYPE_ARTIST,
    TYPE_FAVORITE,
    TYPE_PLAYLIST,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)


def _check_required_files() -> None:
    for filepath, label in [
        (CSV_FILE, "CSV"),
        (BROWSER_JSON, "browser.json"),
    ]:
        if not Path(filepath).exists():
            log.error(f"Fichier {label} introuvable : {filepath}")
            sys.exit(1)


def _build_yt_client() -> YTMusic:
    session = requests.Session()
    session.request = functools.partial(session.request, timeout=15)
    return YTMusic(BROWSER_JSON, requests_session=session)


def _write_not_found(items: list[str]) -> None:
    if not items:
        return
    path = Path(OUTPUT_DIR) / "non_trouves.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(items))
    log.info(f"{len(items)} éléments non trouvés -> {path}")


def main() -> None:
    _check_required_files()
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

    auth.check_auth(BROWSER_JSON)

    log.info("Connexion à YouTube Music...")
    yt = _build_yt_client()

    log.info(f"Chargement du CSV : {CSV_FILE}")
    entries = csv_loader.load(CSV_FILE)
    groups = csv_loader.group_by_type(entries)

    # Chargement unique de la bibliothèque de playlists
    registry = playlist.PlaylistRegistry(yt)

    not_found: list[str] = []
    start = time.time()

    # ── PLAYLISTS ─────────────────────────────────────────────────────────────

    playlist_entries = groups.get(TYPE_PLAYLIST, [])

    if playlist_entries:
        log.info("=" * 60)
        log.info("IMPORT DES PLAYLISTS")
        log.info("=" * 60)

        for playlist_name, tracks in csv_loader.group_playlists_by_name(playlist_entries).items():
            log.info("-" * 60)
            log.info(f"Playlist : {playlist_name}")
            log.info("-" * 60)

            results = search.resolve_tracks(yt, tracks)

            video_ids = list(dict.fromkeys(vid for vid in results.values() if vid))

            for i, track in enumerate(tracks):
                if results.get(i) is None:
                    not_found.append(f"[PLAYLIST] {track['title']} - {track['artist']}")

            # get_or_create utilise le registre local — aucun appel réseau supplémentaire
            playlist_id = registry.get_or_create(playlist_name)
            if playlist_id is None:
                log.warning(f"Playlist '{playlist_name}' ignorée (rate limit YouTube Music).")
                not_found.append(f"[SKIPPED] {playlist_name}")
                continue

            added = playlist.populate(yt, registry, playlist_id, video_ids)

            log.info(f"Playlist '{playlist_name}' : {added}/{len(video_ids)} titres ajoutés")

    # ── FAVORIS ───────────────────────────────────────────────────────────────

    favorite_entries = groups.get(TYPE_FAVORITE, [])

    if favorite_entries:
        log.info("=" * 60)
        log.info("IMPORT DES FAVORIS")
        log.info("=" * 60)

        results = search.resolve_tracks(yt, favorite_entries)
        video_ids = [vid for vid in results.values() if vid]

        for i, track in enumerate(favorite_entries):
            if results.get(i) is None:
                not_found.append(f"[FAVORITE] {track['title']} - {track['artist']}")

        success, failed = favorites.like_tracks(yt, video_ids)
        log.info(f"Favoris : {success} succès / {failed} échecs")

    # ── ARTISTES ──────────────────────────────────────────────────────────────

    artist_entries = groups.get(TYPE_ARTIST, [])

    if artist_entries:
        log.info("=" * 60)
        log.info("ABONNEMENTS ARTISTES")
        log.info("=" * 60)

        results = search.resolve_artists(yt, artist_entries)
        channel_ids = [cid for cid in results.values() if cid]

        for i, artist in enumerate(artist_entries):
            if results.get(i) is None:
                not_found.append(f"[ARTIST] {artist['artist']}")

        success, failed = favorites.subscribe_artists(yt, channel_ids)
        log.info(f"Artistes : {success} abonnements / {failed} échecs")

    # ─────────────────────────────────────────────────────────────────────────

    _write_not_found(not_found)

    log.info("=" * 60)
    log.info(f"Import terminé en {time.time() - start:.1f}s")
    log.info("=" * 60)


if __name__ == "__main__":
    main()
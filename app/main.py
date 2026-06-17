import functools
import logging
import sys
import threading
import time
from pathlib import Path

import requests
from ytmusicapi import YTMusic

import auth
import cache as cache_module
import csv_loader
import favorites
import playlist
import search
from config import (
    BROWSER_JSON,
    CACHE_FILE,
    CSV_FILE,
    OUTPUT_DIR,
    TYPE_ALBUM,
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


def _write_unsupported_albums(entries: list[dict]) -> None:
    if not entries:
        return
    path = Path(OUTPUT_DIR) / "albums_non_supportes.txt"
    lines = [f"{e['title']} - {e['artist']}" for e in entries]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    log.warning(f"  {len(entries)} album(s) ignoré(s) -> {path}")


def _write_like_failures(video_ids: list[str]) -> None:
    if not video_ids:
        return
    path = Path(OUTPUT_DIR) / "likes_echoues.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(video_ids))
    log.info(f"{len(video_ids)} like(s) échoué(s) -> {path}")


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

    # Cache chargé une seule fois et partagé entre toutes les recherches
    shared_cache = cache_module.load(CACHE_FILE)

    not_found: list[str] = []
    start = time.time()

    # ── LIKES en arrière-plan ─────────────────────────────────────────────────
    # Lancé en premier pour s'exécuter en parallèle de l'import des playlists

    favorite_entries = groups.get(TYPE_FAVORITE, [])
    like_thread: threading.Thread | None = None
    like_failed_ids: list[str] = []

    if favorite_entries:
        log.info("=" * 60)
        log.info("IMPORT DES FAVORIS (arrière-plan)")
        log.info("=" * 60)

        fav_results = search.resolve_tracks(yt, favorite_entries, shared_cache)
        fav_video_ids = [fav_results[i] for i in sorted(fav_results) if fav_results[i]]

        for i, track in enumerate(favorite_entries):
            if fav_results.get(i) is None:
                not_found.append(f"[FAVORITE] {track['title']} - {track['artist']}")

        like_thread, like_failed_ids = favorites.like_tracks_background(yt, fav_video_ids)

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

            results = search.resolve_tracks(yt, tracks, shared_cache)
            video_ids = list(dict.fromkeys(results[i] for i in sorted(results) if results[i]))

            for i, track in enumerate(tracks):
                if results.get(i) is None:
                    not_found.append(f"[PLAYLIST] {track['title']} - {track['artist']}")

            playlist_id = registry.get_or_create(playlist_name)
            if playlist_id is None:
                log.warning(f"Playlist '{playlist_name}' ignorée (rate limit YouTube Music).")
                not_found.append(f"[SKIPPED] {playlist_name}")
                continue

            added = playlist.populate(yt, registry, playlist_id, video_ids)
            log.info(f"Playlist '{playlist_name}' : {added}/{len(video_ids)} titres ajoutés")

    # ── ATTENTE LIKES ─────────────────────────────────────────────────────────

    if like_thread is not None:
        log.info("Attente de la fin des likes en arrière-plan...")
        like_thread.join()
        log.info("Likes terminés.")
        _write_like_failures(like_failed_ids)

    # ── ARTISTES ──────────────────────────────────────────────────────────────

    artist_entries = groups.get(TYPE_ARTIST, [])

    if artist_entries:
        log.info("=" * 60)
        log.info("ABONNEMENTS ARTISTES")
        log.info("=" * 60)

        results = search.resolve_artists(yt, artist_entries, shared_cache)
        channel_ids = [cid for cid in results.values() if cid]

        for i, artist in enumerate(artist_entries):
            if results.get(i) is None:
                not_found.append(f"[ARTIST] {artist['artist']}")

        success, failed = favorites.subscribe_artists(yt, channel_ids)
        log.info(f"Artistes : {success} abonnements / {failed} échecs")

    # ── ALBUMS ───────────────────────────────────────────────────────────────

    album_entries = groups.get(TYPE_ALBUM, [])
    if album_entries:
        log.info("=" * 60)
        log.warning(f"  {len(album_entries)} album(s) détecté(s) — type non supporté par l'API YTMusic.")
        log.warning("  Les albums seront enregistrés dans albums_non_supportes.txt.")
        log.info("=" * 60)
        _write_unsupported_albums(album_entries)

    # ─────────────────────────────────────────────────────────────────────────

    _write_not_found(not_found)

    log.info("=" * 60)
    log.info(f"Import terminé en {time.time() - start:.1f}s")
    log.info("=" * 60)


if __name__ == "__main__":
    main()
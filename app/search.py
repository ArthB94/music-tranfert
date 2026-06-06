import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from ytmusicapi import YTMusic

import cache as cache_module
from config import CACHE_FILE, DELAY, WORKERS  # CACHE_FILE gardé pour cache_module.save

log = logging.getLogger(__name__)


# ── Recherche de titres ───────────────────────────────────────────────────────

def _search_track(yt: YTMusic, index: int, total: int, title: str, artist: str) -> tuple[int, str | None, str]:
    query = f"{title} {artist}"
    label = f"{title} - {artist}"
    try:
        results = yt.search(query, filter="songs", limit=1)
        if results:
            video_id = results[0]["videoId"]
            log.info(f"[{index}/{total}] OK : {label}")
            time.sleep(DELAY)
            return index, video_id, label
    except Exception as e:
        log.warning(f"[{index}/{total}] Erreur pour '{label}' : {e}")
    log.warning(f"[{index}/{total}] Non trouvé : {label}")
    time.sleep(DELAY)
    return index, None, label


def resolve_tracks(yt: YTMusic, tracks: list[dict], cache: dict) -> dict[int, str | None]:
    """
    Résout chaque piste en un videoId YTMusic.
    Le cache est partagé et muté en place — chargé une seule fois dans main.py.
    Retourne un dict {index: videoId | None}.
    """
    total = len(tracks)
    results: dict[int, str | None] = {}
    to_search: list[tuple[int, dict]] = []

    for i, track in enumerate(tracks):
        key = cache_module.make_key("track", track["title"], track["artist"])
        if key in cache and cache[key] is not None:
            results[i] = cache[key]
        else:
            to_search.append((i, track))

    cached_count = total - len(to_search)
    log.info(f"  Titres : {cached_count} en cache, {len(to_search)} à rechercher...")

    if to_search:
        with ThreadPoolExecutor(max_workers=WORKERS) as executor:
            futures = {
                executor.submit(_search_track, yt, idx + 1, total, t["title"], t["artist"]): (idx, t)
                for idx, t in to_search
            }
            for future in as_completed(futures):
                orig_idx, track = futures[future]
                _, video_id, _ = future.result()
                results[orig_idx] = video_id
                cache[cache_module.make_key("track", track["title"], track["artist"])] = video_id

        cache_module.save(CACHE_FILE, cache)
        log.info(f"  Cache mis à jour -> {CACHE_FILE}")

    return results


# ── Recherche d'artistes ──────────────────────────────────────────────────────

def _search_artist(yt: YTMusic, index: int, total: int, artist: str) -> tuple[int, str | None]:
    try:
        results = yt.search(artist, filter="artists", limit=1)
        if results:
            channel_id = results[0].get("browseId")
            if channel_id:
                log.info(f"[{index}/{total}] Artiste trouvé : {artist}")
                time.sleep(DELAY)
                return index, channel_id
    except Exception as e:
        log.warning(f"[{index}/{total}] Erreur artiste '{artist}' : {e}")
    log.warning(f"[{index}/{total}] Artiste non trouvé : {artist}")
    time.sleep(DELAY)
    return index, None


def resolve_artists(yt: YTMusic, artists: list[dict], cache: dict) -> dict[int, str | None]:
    """
    Résout chaque entrée artiste en un browseId YTMusic.
    Le cache est partagé et muté en place — chargé une seule fois dans main.py.
    Retourne un dict {index: browseId | None}.
    """
    total = len(artists)
    results: dict[int, str | None] = {}
    to_search: list[tuple[int, dict]] = []

    for i, entry in enumerate(artists):
        key = cache_module.make_key("artist", entry["artist"])
        if key in cache and cache[key] is not None:
            results[i] = cache[key]
        else:
            to_search.append((i, entry))

    cached_count = total - len(to_search)
    log.info(f"  Artistes : {cached_count} en cache, {len(to_search)} à rechercher...")

    if to_search:
        with ThreadPoolExecutor(max_workers=WORKERS) as executor:
            futures = {
                executor.submit(_search_artist, yt, idx + 1, total, e["artist"]): (idx, e)
                for idx, e in to_search
            }
            for future in as_completed(futures):
                orig_idx, entry = futures[future]
                _, channel_id = future.result()
                results[orig_idx] = channel_id
                cache[cache_module.make_key("artist", entry["artist"])] = channel_id

        cache_module.save(CACHE_FILE, cache)

    return results
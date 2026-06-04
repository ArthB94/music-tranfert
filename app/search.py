import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from ytmusicapi import YTMusic

import cache as cache_module
from config import CACHE_FILE, DELAY, WORKERS

log = logging.getLogger(__name__)


def _search_one(yt: YTMusic, index: int, total: int, title: str, artist: str) -> tuple[int, str | None, str]:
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


def resolve_tracks(yt: YTMusic, tracks: list[dict]) -> dict[int, str | None]:
    """
    Résout chaque piste en un videoId YTMusic.
    Utilise le cache pour éviter les recherches déjà effectuées.

    Retourne un dict {index: videoId | None}.
    """
    total = len(tracks)
    cache = cache_module.load(CACHE_FILE)

    # Sépare les pistes déjà en cache de celles à rechercher
    results: dict[int, str | None] = {}
    to_search: list[tuple[int, dict]] = []

    for i, track in enumerate(tracks):
        key = cache_module.make_key(track["title"], track["artist"])
        if key in cache:
            results[i] = cache[key]
        else:
            to_search.append((i, track))

    cached_count = total - len(to_search)
    log.info(f"Phase 1/2 - Recherche : {cached_count} en cache, {len(to_search)} à rechercher...")

    if to_search:
        log.info(f"  Lancement de {len(to_search)} recherches ({WORKERS} workers)...")
        with ThreadPoolExecutor(max_workers=WORKERS) as executor:
            futures = {
                executor.submit(_search_one, yt, idx + 1, total, t["title"], t["artist"]): (idx, t)
                for idx, t in to_search
            }
            for future in as_completed(futures):
                orig_idx, track = futures[future]
                _, video_id, _ = future.result()
                results[orig_idx] = video_id
                cache[cache_module.make_key(track["title"], track["artist"])] = video_id

        cache_module.save(CACHE_FILE, cache)
        log.info(f"  Cache mis à jour -> {CACHE_FILE}")

    return results

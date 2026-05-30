import csv
import functools
import json
import logging
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from ytmusicapi import YTMusic

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)

# ── Config depuis variables d'environnement ───────────────────────────────────
CSV_FILE = os.getenv("CSV_FILE", "/data/input/playlist.csv")
PLAYLIST_NAME = os.getenv("PLAYLIST_NAME", "Ma Playlist Importée")
BROWSER_JSON = os.getenv("BROWSER_JSON", "/data/input/browser.json")
COL_TITLE = os.getenv("COLUMN_TITLE", "Titre")
COL_ARTIST = os.getenv("COLUMN_ARTIST", "Artiste")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "/data/output")
WORKERS = int(os.getenv("WORKERS", "5"))
DELAY = float(os.getenv("DELAY_SECONDS", "0.2"))
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "50"))
BATCH_DELAY = float(os.getenv("BATCH_DELAY", "2.0"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))

CACHE_FILE = os.getenv("CACHE_FILE", "/data/output/search_cache.json")


# ── Vérification du browser.json au démarrage ────────────────────────────────


def check_auth(browser_json_path: str) -> None:
    """
    Vérifie que le browser.json contient un token valide en faisant
    une requête légère à l'API YTMusic avant de commencer l'import.
    Arrête le script avec un message clair si le token est expiré.
    """
    try:
        with open(browser_json_path, encoding="utf-8") as f:
            headers = json.load(f)
    except Exception as e:
        log.error(f"Impossible de lire {browser_json_path} : {e}")
        sys.exit(1)

    auth = headers.get("authorization", "")
    cookie = headers.get("cookie", "")

    if not auth or not cookie:
        log.error("browser.json invalide : 'authorization' ou 'cookie' manquant.")
        log.error("Régénère le fichier avec setup_windows.bat")
        sys.exit(1)

    # Teste l'auth avec une requête légère (récupère les playlists)
    log.info("Vérification du token d'authentification...")
    try:
        s = requests.Session()
        s.request = functools.partial(s.request, timeout=10)
        yt_test = YTMusic(browser_json_path, requests_session=s)
        yt_test.get_library_playlists(limit=1)
        log.info("✅ Token valide.")
    except Exception as e:
        err = str(e)
        log.error(f"Erreur brute : {type(e).__name__}: {err}")
        if "401" in err or "Expecting value" in err or "JSONDecodeError" in err:
            log.error("=" * 55)
            log.error("❌ TOKEN EXPIRÉ — Le browser.json n'est plus valide.")
            log.error("   Le token SAPISIDHASH expire après ~1 heure.")
            log.error("   → Relance setup_windows.bat pour en générer un nouveau,")
            log.error("     puis relance immédiatement l'import.")
            log.error("=" * 55)
        else:
            log.error(f"Erreur d'authentification inattendue : {type(e).__name__}: {e}")
        sys.exit(1)


def load_csv(path: str) -> list[dict]:
    tracks = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if COL_TITLE not in row or COL_ARTIST not in row:
                log.error(
                    f"Colonnes attendues : '{COL_TITLE}' et '{COL_ARTIST}'. " f"Colonnes trouvees : {list(row.keys())}"
                )
                sys.exit(1)
            tracks.append(
                {
                    "title": row[COL_TITLE].strip(),
                    "artist": row[COL_ARTIST].strip(),
                }
            )
    return tracks


def cache_key(title: str, artist: str) -> str:
    return f"{title.lower()}|||{artist.lower()}"


def load_cache(path: str) -> dict:
    p = Path(path)
    if p.exists():
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            log.info(f"Cache charge : {len(data)} entrees trouvees dans {p}")
            return data
        except Exception as e:
            log.warning(f"Cache illisible, on repart de zero : {e}")
    return {}


def save_cache(path: str, cache: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def search_track(yt: YTMusic, index: int, total: int, title: str, artist: str) -> tuple[int, str | None, str]:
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
    log.warning(f"[{index}/{total}] Non trouve : {label}")
    time.sleep(DELAY)
    return index, None, label


def chunks(lst: list, n: int):
    for i in range(0, len(lst), n):
        yield lst[i : i + n]


def is_success(response) -> bool:
    if isinstance(response, str):
        return True
    if isinstance(response, dict):
        status = response.get("status", "")
        return "SUCCEEDED" in status
    return False


def add_batch_with_retry(yt: YTMusic, playlist_id: str, batch: list[str], batch_num: int, total_batches: int) -> int:
    batch = list(dict.fromkeys(batch))

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = yt.add_playlist_items(playlist_id, batch)

            if is_success(response):
                log.info(f"  Batch {batch_num}/{total_batches} : {len(batch)} titres ajoutes")
                return len(batch)

            log.warning(f"  Batch {batch_num} tentative {attempt} : reponse non valide : {response!r}")

        except Exception as e:
            err = str(e)
            if "401" in err or "Expecting value" in err:
                log.error("=" * 55)
                log.error("❌ TOKEN EXPIRÉ en cours d'import.")
                log.error("   Relance setup_windows.bat puis relance l'import.")
                log.error("   Les titres déjà trouvés sont en cache — la recherche")
                log.error("   ne sera pas refaite.")
                log.error("=" * 55)
                sys.exit(1)
            log.warning(f"  Batch {batch_num} tentative {attempt} : erreur : {e!r}")

        time.sleep(BATCH_DELAY * attempt)

    log.error(f"  Batch {batch_num} : échec après {MAX_RETRIES} tentatives.")
    return 0


def main() -> None:
    for filepath, label in [(CSV_FILE, "CSV"), (BROWSER_JSON, "browser.json")]:
        if not Path(filepath).exists():
            log.error(f"Fichier {label} introuvable : {filepath}")
            sys.exit(1)

    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

    # Vérifie le token avant de commencer
    check_auth(BROWSER_JSON)

    log.info("Connexion a YouTube Music...")
    s = requests.Session()
    s.request = functools.partial(s.request, timeout=15)
    yt = YTMusic(BROWSER_JSON, requests_session=s)

    log.info(f"Chargement du CSV : {CSV_FILE}")
    tracks = load_csv(CSV_FILE)
    total = len(tracks)
    log.info(f"{total} titres a importer")

    # ── Phase 1 : Recherches avec cache ──────────────────────────────────────
    log.info("-" * 50)
    cache = load_cache(CACHE_FILE)

    to_search = []
    for i, t in enumerate(tracks):
        key = cache_key(t["title"], t["artist"])
        if key not in cache:
            to_search.append((i, t))

    cached_count = total - len(to_search)
    log.info(f"Phase 1/2 - Recherche : {cached_count} en cache, {len(to_search)} a rechercher...")
    start = time.time()

    results: dict[int, str | None] = {}
    not_found_labels: list[str] = []

    for i, t in enumerate(tracks):
        key = cache_key(t["title"], t["artist"])
        if key in cache:
            results[i] = cache[key]

    if to_search:
        log.info(f"  Lancement de {len(to_search)} recherches ({WORKERS} workers)...")
        with ThreadPoolExecutor(max_workers=WORKERS) as executor:
            futures = {
                executor.submit(search_track, yt, idx + 1, total, t["title"], t["artist"]): (idx, t)
                for idx, t in to_search
            }
            for future in as_completed(futures):
                orig_idx, t = futures[future]
                _, video_id, _ = future.result()
                results[orig_idx] = video_id
                cache[cache_key(t["title"], t["artist"])] = video_id

        save_cache(CACHE_FILE, cache)
        log.info(f"  Cache mis a jour -> {CACHE_FILE}")

    for i, t in enumerate(tracks):
        if results.get(i) is None:
            not_found_labels.append(f"{t['title']} - {t['artist']}")

    elapsed = time.time() - start
    found_ids = [results[i] for i in range(total) if results.get(i)]
    found_ids = list(dict.fromkeys(found_ids))

    log.info(f"Recherche terminée : {len(found_ids)}/{total} titres trouvés")

    log.info("-" * 50)
    batch_list = list(chunks(found_ids, BATCH_SIZE))
    log.info(f"Phase 2/2 - Ajout en playlist ({len(batch_list)} batches de {BATCH_SIZE})...")

    log.info(f"Creation de la playlist '{PLAYLIST_NAME}'...")
    try:
        playlist_id = yt.create_playlist(PLAYLIST_NAME, "Importee depuis CSV via Docker")
    except Exception as e:
        err = str(e)
        if "401" in err or "Expecting value" in err:
            log.error("=" * 55)
            log.error("❌ TOKEN EXPIRÉ — Impossible de créer la playlist.")
            log.error("   Relance setup_windows.bat puis relance l'import.")
            log.error("=" * 55)
        else:
            log.error(f"Erreur lors de la création de la playlist : {e}")
        sys.exit(1)

    log.info(f"Playlist creee (id: {playlist_id})")

    added = 0
    failed_ids = []

    for i, batch in enumerate(batch_list, start=1):
        n = add_batch_with_retry(yt, playlist_id, batch, i, len(batch_list))
        if n > 0:
            added += n
        else:
            failed_ids.extend(batch)
        time.sleep(BATCH_DELAY)

    if failed_ids:
        log.info("-" * 50)
        log.info(f"Retry individuel pour {len(failed_ids)} titres en echec...")
        recovered = 0
        for video_id in failed_ids:
            try:
                response = yt.add_playlist_items(playlist_id, [video_id])
                if is_success(response):
                    recovered += 1
            except Exception as e:
                log.warning(f"  Echec definitif pour {video_id} : {e!r}")
            time.sleep(1.0)
        added += recovered
        log.info(f"  {recovered}/{len(failed_ids)} titres recuperes")

    total_time = time.time() - start
    log.info("-" * 50)
    log.info(f"Termine en {total_time:.1f}s - {added}/{len(found_ids)} titres ajoutes.")

    if not_found_labels:
        log.info(f"{len(not_found_labels)} titres non trouves -> non_trouves.txt")
        path = Path(OUTPUT_DIR) / "non_trouves.txt"
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(not_found_labels))

    log.info(f"Playlist : https://music.youtube.com/playlist?list={playlist_id}")


if __name__ == "__main__":
    main()

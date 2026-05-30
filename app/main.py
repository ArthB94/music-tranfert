import csv
import os
import sys
import time
import logging
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from ytmusicapi import YTMusic

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)

# ── Config depuis variables d'environnement ───────────────────────────────────
CSV_FILE      = os.getenv("CSV_FILE",      "/data/input/playlist.csv")
PLAYLIST_NAME = os.getenv("PLAYLIST_NAME", "Ma Playlist Importée")
BROWSER_JSON  = os.getenv("BROWSER_JSON",  "/data/input/browser.json")
COL_TITLE     = os.getenv("COLUMN_TITLE",  "Titre")
COL_ARTIST    = os.getenv("COLUMN_ARTIST", "Artiste")
OUTPUT_DIR    = os.getenv("OUTPUT_DIR",    "/data/output")

# Nombre de workers parallèles pour les recherches
WORKERS       = int(os.getenv("WORKERS",        "5"))
# Délai entre requêtes PAR worker (secondes)
DELAY         = float(os.getenv("DELAY_SECONDS", "0.2"))
# Taille des batches pour l'ajout en playlist
BATCH_SIZE    = int(os.getenv("BATCH_SIZE",      "50"))


def load_csv(path: str) -> list[dict]:
    """Charge le CSV et retourne une liste de dicts."""
    tracks = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if COL_TITLE not in row or COL_ARTIST not in row:
                log.error(
                    f"Colonnes attendues : '{COL_TITLE}' et '{COL_ARTIST}'. "
                    f"Colonnes trouvées : {list(row.keys())}"
                )
                sys.exit(1)
            tracks.append({
                "title":  row[COL_TITLE].strip(),
                "artist": row[COL_ARTIST].strip(),
            })
    return tracks


def search_track(yt: YTMusic, index: int, total: int, title: str, artist: str) -> tuple[int, str | None, str]:
    """Recherche un titre, retourne (index_original, videoId|None, label)."""
    query = f"{title} {artist}"
    label = f"{title} — {artist}"
    try:
        results = yt.search(query, filter="songs", limit=1)
        if results:
            video_id = results[0]["videoId"]
            log.info(f"[{index}/{total}] ✅ {label}")
            time.sleep(DELAY)
            return index, video_id, label
    except Exception as e:
        log.warning(f"[{index}/{total}] ⚠️  Erreur pour '{label}' : {e}")
    log.warning(f"[{index}/{total}] ❌ Non trouvé : {label}")
    time.sleep(DELAY)
    return index, None, label


def chunks(lst: list, n: int):
    """Découpe une liste en morceaux de taille n."""
    for i in range(0, len(lst), n):
        yield lst[i:i + n]


def main() -> None:
    for filepath, label in [(CSV_FILE, "CSV"), (BROWSER_JSON, "browser.json")]:
        if not Path(filepath).exists():
            log.error(f"Fichier {label} introuvable : {filepath}")
            sys.exit(1)

    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

    log.info("Connexion à YouTube Music...")
    yt = YTMusic(BROWSER_JSON)

    log.info(f"Chargement du CSV : {CSV_FILE}")
    tracks = load_csv(CSV_FILE)
    total = len(tracks)
    log.info(f"{total} titres à importer ({WORKERS} workers parallèles, batch size {BATCH_SIZE})")

    log.info(f"Création de la playlist '{PLAYLIST_NAME}'...")
    playlist_id = yt.create_playlist(PLAYLIST_NAME, "Importée depuis CSV via Docker")
    log.info(f"Playlist créée (id: {playlist_id})")

    # ── Phase 1 : Recherches parallèles ──────────────────────────────────────
    log.info("─" * 50)
    log.info(f"Phase 1/2 — Recherche des titres ({WORKERS} en parallèle)...")
    start = time.time()

    # Résultats indexés pour conserver l'ordre du CSV
    results: dict[int, str | None] = {}
    not_found_labels: list[str] = []

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = {
            executor.submit(search_track, yt, i + 1, total, t["title"], t["artist"]): i
            for i, t in enumerate(tracks)
        }
        for future in as_completed(futures):
            idx, video_id, label = future.result()
            results[idx - 1] = video_id
            if video_id is None:
                not_found_labels.append(label)

    elapsed = time.time() - start
    found_ids = [results[i] for i in range(total) if results.get(i)]
    log.info(f"Recherche terminée en {elapsed:.1f}s — {len(found_ids)}/{total} titres trouvés")

    # ── Phase 2 : Ajout en batch ──────────────────────────────────────────────
    log.info("─" * 50)
    log.info(f"Phase 2/2 — Ajout en playlist par batches de {BATCH_SIZE}...")

    added = 0
    for i, batch in enumerate(chunks(found_ids, BATCH_SIZE)):
        try:
            yt.add_playlist_items(playlist_id, batch)
            added += len(batch)
            log.info(f"  Batch {i + 1} : {added}/{len(found_ids)} titres ajoutés")
            time.sleep(0.5)  # petit délai entre batches
        except Exception as e:
            log.warning(f"  ⚠️  Erreur batch {i + 1} : {e}")

    # ── Résumé ────────────────────────────────────────────────────────────────
    total_time = time.time() - start
    log.info("─" * 50)
    log.info(f"✅ Terminé en {total_time:.1f}s — {added}/{total} titres ajoutés avec succès.")

    if not_found_labels:
        log.info(f"❌ {len(not_found_labels)} titres non trouvés → non_trouves.txt")
        path = Path(OUTPUT_DIR) / "non_trouves.txt"
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(not_found_labels))

    log.info(f"🎵 Playlist : https://music.youtube.com/playlist?list={playlist_id}")


if __name__ == "__main__":
    main()
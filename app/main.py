import csv
import os
import sys
import time
import logging
from pathlib import Path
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

# Délai entre chaque requête (secondes) pour éviter le rate-limiting
DELAY_BETWEEN_REQUESTS = float(os.getenv("DELAY_SECONDS", "0.5"))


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


def search_track(yt: YTMusic, title: str, artist: str) -> str | None:
    """Recherche un titre sur YouTube Music, retourne le videoId ou None."""
    query = f"{title} {artist}"
    try:
        results = yt.search(query, filter="songs", limit=1)
        if results:
            return results[0]["videoId"]
    except Exception as e:
        log.warning(f"Erreur lors de la recherche de '{query}' : {e}")
    return None


def save_not_found(not_found: list[str], output_dir: str) -> None:
    """Sauvegarde les titres non trouvés dans un fichier texte."""
    path = Path(output_dir) / "non_trouves.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(not_found))
    log.info(f"Titres non trouvés exportés → {path}")


def main() -> None:
    # Vérifications des fichiers requis
    for filepath, label in [(CSV_FILE, "CSV"), (BROWSER_JSON, "browser.json")]:
        if not Path(filepath).exists():
            log.error(f"Fichier {label} introuvable : {filepath}")
            sys.exit(1)

    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)

    log.info("Connexion à YouTube Music...")
    yt = YTMusic(BROWSER_JSON)

    log.info(f"Chargement du CSV : {CSV_FILE}")
    tracks = load_csv(CSV_FILE)
    log.info(f"{len(tracks)} titres à importer")

    log.info(f"Création de la playlist '{PLAYLIST_NAME}'...")
    playlist_id = yt.create_playlist(PLAYLIST_NAME, "Importée depuis CSV via Docker")
    log.info(f"Playlist créée (id: {playlist_id})")

    not_found = []
    success   = 0

    for i, track in enumerate(tracks, start=1):
        title  = track["title"]
        artist = track["artist"]

        log.info(f"[{i}/{len(tracks)}] Recherche : {title} — {artist}")
        video_id = search_track(yt, title, artist)

        if video_id:
            try:
                yt.add_playlist_items(playlist_id, [video_id])
                log.info(f"  ✅ Ajouté (videoId: {video_id})")
                success += 1
            except Exception as e:
                log.warning(f"  ⚠️  Impossible d'ajouter '{title}' : {e}")
                not_found.append(f"{title} - {artist}")
        else:
            log.warning(f"  ❌ Non trouvé")
            not_found.append(f"{title} - {artist}")

        time.sleep(DELAY_BETWEEN_REQUESTS)

    # Résumé final
    log.info("─" * 50)
    log.info(f"Terminé ! {success}/{len(tracks)} titres ajoutés avec succès.")
    if not_found:
        log.info(f"{len(not_found)} titres non trouvés.")
        save_not_found(not_found, OUTPUT_DIR)

    log.info(f"Playlist disponible sur : https://music.youtube.com/playlist?list={playlist_id}")


if __name__ == "__main__":
    main()

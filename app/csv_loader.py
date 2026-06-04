import csv
import logging
import sys

from config import COL_ARTIST, COL_TITLE

log = logging.getLogger(__name__)


def load(path: str) -> list[dict]:
    """
    Lit le CSV et retourne une liste de dicts avec les clés 'title' et 'artist'.
    Arrête le script si les colonnes attendues sont absentes.
    """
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
            tracks.append(
                {
                    "title": row[COL_TITLE].strip(),
                    "artist": row[COL_ARTIST].strip(),
                }
            )
    return tracks

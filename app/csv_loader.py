import csv
import logging
import sys
from collections import defaultdict

from config import (
    COL_ALBUM,
    COL_ARTIST,
    COL_PLAYLIST_NAME,
    COL_TITLE,
    COL_TYPE,
    TYPE_ALBUM,
    TYPE_ARTIST,
    TYPE_FAVORITE,
    TYPE_PLAYLIST,
)

log = logging.getLogger(__name__)

REQUIRED_COLUMNS = {COL_TITLE, COL_ARTIST, COL_PLAYLIST_NAME, COL_TYPE}
TYPE_ALBUM  = "Album"
VALID_TYPES = {TYPE_PLAYLIST, TYPE_FAVORITE, TYPE_ARTIST, TYPE_ALBUM}


def _validate_columns(row: dict) -> None:
    missing = REQUIRED_COLUMNS - set(row.keys())
    if missing:
        log.error(f"Colonnes manquantes dans le CSV : {missing}")
        log.error(f"Colonnes trouvées : {list(row.keys())}")
        sys.exit(1)


def _parse_row(row: dict) -> dict:
    entry_type = row[COL_TYPE].strip()
    if entry_type not in VALID_TYPES:
        log.warning(f"Type inconnu '{entry_type}' ignoré pour : {row[COL_TITLE].strip()}")
        return None
    title  = row[COL_TITLE].strip()
    artist = row[COL_ARTIST].strip()

    # Pour Type=Artist, le nom est dans Track name si Artist name est vide
    if entry_type == TYPE_ARTIST and not artist and title:
        artist = title
        title  = ""

    return {
        "title":         title,
        "artist":        artist,
        "album":         row.get(COL_ALBUM, "").strip(),
        "playlist_name": row[COL_PLAYLIST_NAME].strip(),
        "type":          entry_type,
    }


def load(path: str) -> list[dict]:
    """
    Lit le CSV et retourne une liste de dicts normalisés.
    Chaque dict contient : title, artist, album, playlist_name, type.
    """
    entries = []
    validated = False

    with open(path, newline="", encoding="utf-8-sig") as f:
        sample = f.read(4096)
        f.seek(0)

        dialect = csv.Sniffer().sniff(sample, delimiters=";,")
        reader = csv.DictReader(f, dialect=dialect)

        for row in reader:
            if not validated:
                _validate_columns(row)
                validated = True
            entry = _parse_row(row)
            if entry:
                entries.append(entry)

    log.info(f"CSV chargé : {len(entries)} entrées valides")
    return entries


def group_by_type(entries: list[dict]) -> dict[str, list[dict]]:
    """
    Regroupe les entrées par type : 'Playlist', 'Favorite', 'Artist'.
    """
    groups: dict[str, list[dict]] = defaultdict(list)
    for entry in entries:
        groups[entry["type"]].append(entry)
    return dict(groups)


def group_playlists_by_name(playlist_entries: list[dict]) -> dict[str, list[dict]]:
    """
    Regroupe les entrées de type Playlist par playlist_name.
    """
    groups: dict[str, list[dict]] = defaultdict(list)
    for entry in playlist_entries:
        groups[entry["playlist_name"]].append(entry)
    return dict(groups)
import os

# Fichiers
CSV_FILE    = os.getenv("CSV_FILE",     "/data/input/playlist.csv")
BROWSER_JSON = os.getenv("BROWSER_JSON", "/data/input/browser.json")
OUTPUT_DIR  = os.getenv("OUTPUT_DIR",   "/data/output")
CACHE_FILE  = os.getenv("CACHE_FILE",   "/data/output/search_cache.json")

# Noms de colonnes CSV
COL_TITLE  = os.getenv("COLUMN_TITLE",  "Titre")
COL_ARTIST = os.getenv("COLUMN_ARTIST", "Artiste")

# Playlist
PLAYLIST_NAME = os.getenv("PLAYLIST_NAME", "Ma Playlist Importée")

# Performances & retry
WORKERS     = int(os.getenv("WORKERS",        "5"))
DELAY       = float(os.getenv("DELAY_SECONDS", "0.2"))
BATCH_SIZE  = int(os.getenv("BATCH_SIZE",      "50"))
BATCH_DELAY = float(os.getenv("BATCH_DELAY",   "2.0"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES",     "3"))

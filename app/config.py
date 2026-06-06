import os

# Fichiers
CSV_FILE    = os.getenv("CSV_FILE",     "/data/input/library.csv")
BROWSER_JSON = os.getenv("BROWSER_JSON", "/data/input/browser.json")
OUTPUT_DIR  = os.getenv("OUTPUT_DIR",   "/data/output")
CACHE_FILE  = os.getenv("CACHE_FILE",   "/data/output/search_cache.json")

# Noms de colonnes CSV
COL_TITLE         = os.getenv("COLUMN_TITLE",         "Track name")
COL_ARTIST        = os.getenv("COLUMN_ARTIST",        "Artist name")
COL_ALBUM         = os.getenv("COLUMN_ALBUM",         "Album")
COL_PLAYLIST_NAME = os.getenv("COLUMN_PLAYLIST_NAME", "Playlist name")
COL_TYPE          = os.getenv("COLUMN_TYPE",          "Type")

# Valeurs possibles de la colonne Type
TYPE_PLAYLIST = "Playlist"
TYPE_FAVORITE = "Favorite"
TYPE_ARTIST   = "Artist"
TYPE_ALBUM    = "Album"

# Performances & retry
WORKERS     = int(os.getenv("WORKERS",        "5"))
DELAY       = float(os.getenv("DELAY_SECONDS", "0.2"))
BATCH_SIZE  = int(os.getenv("BATCH_SIZE",      "50"))
BATCH_DELAY = float(os.getenv("BATCH_DELAY",   "2.0"))
MAX_RETRIES    = int(os.getenv("MAX_RETRIES",      "3"))
LIKE_WORKERS   = int(os.getenv("LIKE_WORKERS",    "3"))
ARTIST_WORKERS = int(os.getenv("ARTIST_WORKERS",  "3"))
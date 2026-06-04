import json
import logging
from pathlib import Path

log = logging.getLogger(__name__)


def make_key(kind: str, *parts: str) -> str:
    """
    Génère une clé de cache préfixée par le type de ressource.
    Exemples :
      make_key("track", "Bohemian Rhapsody", "Queen")
      make_key("artist", "Queen")
    """
    normalized = "|".join(p.lower() for p in parts)
    return f"{kind}:{normalized}"


def load(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        log.info(f"Cache chargé : {len(data)} entrées trouvées dans {p}")
        return data
    except Exception as e:
        log.warning(f"Cache illisible, on repart de zéro : {e}")
        return {}


def save(path: str, cache: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)

import logging
import sys
import time

from ytmusicapi import YTMusic

from config import BATCH_DELAY, BATCH_SIZE, MAX_RETRIES

log = logging.getLogger(__name__)

_TOKEN_ERRORS = ("401", "Expecting value")


def _is_token_error(message: str) -> bool:
    return any(marker in message for marker in _TOKEN_ERRORS)


def _log_mid_import_token_error() -> None:
    log.error("=" * 55)
    log.error("❌ TOKEN EXPIRÉ en cours d'import.")
    log.error("   Relance setup_windows.bat puis relance l'import.")
    log.error("   Les titres déjà trouvés sont en cache — la recherche")
    log.error("   ne sera pas refaite.")
    log.error("=" * 55)


def _chunks(lst: list, n: int):
    for i in range(0, len(lst), n):
        yield lst[i : i + n]


def _is_success(response) -> bool:
    if isinstance(response, str):
        return True
    if isinstance(response, dict):
        return "SUCCEEDED" in response.get("status", "")
    return False


def _add_batch_with_retry(
    yt: YTMusic, playlist_id: str, batch: list[str], batch_num: int, total_batches: int
) -> int:
    batch = list(dict.fromkeys(batch))

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = yt.add_playlist_items(playlist_id, batch)
            if _is_success(response):
                log.info(f"  Batch {batch_num}/{total_batches} : {len(batch)} titres ajoutés")
                return len(batch)
            log.warning(f"  Batch {batch_num} tentative {attempt} : réponse non valide : {response!r}")
        except Exception as e:
            err = str(e)
            if _is_token_error(err):
                _log_mid_import_token_error()
                sys.exit(1)
            log.warning(f"  Batch {batch_num} tentative {attempt} : erreur : {e!r}")

        time.sleep(BATCH_DELAY * attempt)

    log.error(f"  Batch {batch_num} : échec après {MAX_RETRIES} tentatives.")
    return 0


def _retry_individually(yt: YTMusic, playlist_id: str, video_ids: list[str]) -> int:
    log.info(f"Retry individuel pour {len(video_ids)} titres en échec...")
    recovered = 0
    for video_id in video_ids:
        try:
            response = yt.add_playlist_items(playlist_id, [video_id])
            if _is_success(response):
                recovered += 1
        except Exception as e:
            log.warning(f"  Échec définitif pour {video_id} : {e!r}")
        time.sleep(1.0)
    log.info(f"  {recovered}/{len(video_ids)} titres récupérés")
    return recovered


def _find_existing(yt: YTMusic, name: str) -> str | None:
    """Retourne l'id de la première playlist portant ce nom, ou None."""
    try:
        playlists = yt.get_library_playlists(limit=100)
        for p in playlists:
            if p.get("title", "").strip() == name:
                return p["playlistId"]
    except Exception as e:
        log.warning(f"Impossible de récupérer les playlists existantes : {e}")
    return None


def get_or_create(yt: YTMusic, name: str) -> str:
    """
    Retourne l'id d'une playlist existante portant ce nom,
    ou en crée une nouvelle si elle n'existe pas.
    """
    existing_id = _find_existing(yt, name)
    if existing_id:
        log.info(f"Playlist existante réutilisée : '{name}' (id: {existing_id})")
        return existing_id

    try:
        playlist_id = yt.create_playlist(name, "Importée depuis CSV via Docker")
        log.info(f"Playlist créée : '{name}' (id: {playlist_id})")
        return playlist_id
    except Exception as e:
        err = str(e)
        if _is_token_error(err):
            log.error("=" * 55)
            log.error("❌ TOKEN EXPIRÉ — Impossible de créer la playlist.")
            log.error("   Relance setup_windows.bat puis relance l'import.")
            log.error("=" * 55)
        else:
            log.error(f"Erreur lors de la création de la playlist '{name}' : {e}")
        sys.exit(1)


def populate(yt: YTMusic, playlist_id: str, video_ids: list[str]) -> int:
    """
    Insère les video_ids dans la playlist par batches.
    Retourne le nombre total de titres ajoutés.
    """
    batches = list(_chunks(video_ids, BATCH_SIZE))
    log.info(f"  Ajout de {len(video_ids)} titres ({len(batches)} batches)...")

    added = 0
    failed_ids: list[str] = []

    for i, batch in enumerate(batches, start=1):
        n = _add_batch_with_retry(yt, playlist_id, batch, i, len(batches))
        if n > 0:
            added += n
        else:
            failed_ids.extend(batch)
        time.sleep(BATCH_DELAY)

    if failed_ids:
        log.info("-" * 50)
        added += _retry_individually(yt, playlist_id, failed_ids)

    return added
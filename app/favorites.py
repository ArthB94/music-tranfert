import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from ytmusicapi import YTMusic

from config import ARTIST_WORKERS, DELAY

log = logging.getLogger(__name__)

_LIKE_DELAY = 1.0


def fetch_liked_ids(yt: YTMusic) -> set[str]:
    """Récupère tous les videoId déjà likés en une seule passe."""
    log.info("  Chargement des titres déjà likés...")
    try:
        data = yt.get_liked_songs(limit=None)
        liked = {t["videoId"] for t in data.get("tracks", []) if t.get("videoId")}
        log.info(f"  {len(liked)} titre(s) déjà liké(s).")
        return liked
    except Exception as e:
        log.warning(f"  Impossible de charger les likes existants : {e}")
        log.warning("  Tous les titres seront traités.")
        return set()


def _like_sequentially(yt: YTMusic, video_ids: list[str], failed_ids: list[str]) -> None:
    """
    Like séquentiel avec _LIKE_DELAY entre chaque requête.
    Remplit failed_ids avec les videoId en échec — liste partagée
    avec le thread principal, récupérable après join().
    """
    total = len(video_ids)
    success = 0

    for i, video_id in enumerate(video_ids, start=1):
        try:
            response = yt.rate_song(video_id, "LIKE")
            if isinstance(response, dict) and response.get("status") == "STATUS_FAILED":
                log.warning(f"  [LIKE {i}/{total}] STATUS_FAILED : {video_id}")
                failed_ids.append(video_id)
            else:
                log.info(f"  [LIKE {i}/{total}] ❤️  {video_id}")
                success += 1
        except Exception as e:
            log.warning(f"  [LIKE {i}/{total}] Échec : {video_id} : {e}")
            failed_ids.append(video_id)
        time.sleep(_LIKE_DELAY)

    log.info(f"  Likes terminés : {success} succès / {len(failed_ids)} échecs.")


def like_tracks_background(yt: YTMusic, video_ids: list[str]) -> tuple[threading.Thread, list[str]]:
    """
    Lance le like en tâche de fond et retourne (thread, failed_ids).
    Appeler thread.join() pour attendre la fin, puis lire failed_ids.

    Les video_ids sont inversés avant traitement : YTMusic affiche les likes
    du plus récent au plus ancien, donc on like de la fin vers le début
    pour que l'ordre affiché corresponde à l'ordre original du CSV.
    """
    already_liked = fetch_liked_ids(yt)
    to_like = [vid for vid in video_ids if vid not in already_liked]

    skipped = len(video_ids) - len(to_like)
    if skipped:
        log.info(f"  {skipped} titre(s) déjà likés ignorés.")

    failed_ids: list[str] = []

    if not to_like:
        log.info("  Tous les titres sont déjà likés.")
        dummy = threading.Thread(target=lambda: None)
        dummy.start()
        return dummy, failed_ids

    to_like_ordered = list(reversed(to_like))
    log.info(f"  Lancement en arrière-plan : {len(to_like_ordered)} titre(s) à liker (1/s)...")

    thread = threading.Thread(
        target=_like_sequentially,
        args=(yt, to_like_ordered, failed_ids),
        daemon=True,
        name="like-worker",
    )
    thread.start()
    return thread, failed_ids


def _subscribe_one(yt: YTMusic, index: int, total: int, channel_id: str) -> tuple[bool, str]:
    try:
        yt.subscribe_artists([channel_id])
        log.info(f"  [{index}/{total}] ✅ Suivi : {channel_id}")
        time.sleep(DELAY)
        return True, channel_id
    except Exception as e:
        log.warning(f"  [{index}/{total}] Échec abonnement {channel_id} : {e}")
        time.sleep(DELAY)
        return False, channel_id


def subscribe_artists(yt: YTMusic, channel_ids: list[str]) -> tuple[int, int]:
    """
    Suit chaque artiste via subscribe_artists.
    Parallélisé avec ARTIST_WORKERS workers.
    Retourne (nb_succès, nb_échecs).
    """
    total = len(channel_ids)
    success = 0
    failed = 0

    log.info(f"  Abonnement à {total} artistes ({ARTIST_WORKERS} workers)...")
    with ThreadPoolExecutor(max_workers=ARTIST_WORKERS) as executor:
        futures = {
            executor.submit(_subscribe_one, yt, i + 1, total, cid): cid
            for i, cid in enumerate(channel_ids)
        }
        for future in as_completed(futures):
            ok, _ = future.result()
            if ok:
                success += 1
            else:
                failed += 1

    return success, failed